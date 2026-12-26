"""Orchestrates analyze -> review -> send -> restore."""
import re
import secrets
from dataclasses import dataclass, field

from .audit.logger import AuditLogger
from .backends.base import BackendAdapter
from .backends.ollama import OllamaAdapter
from .config import Settings
from .detection.base import Span
from .detection.engine import DetectionEngine
from .ingestion.text import normalize
from .redaction.redactor import redact
from .restoration.restorer import restore
from .vault.vault import Vault


class NotFound(Exception):
    pass


@dataclass
class Pending:
    text: str
    spans: list[Span]
    warnings: list[str]


@dataclass
class UserSession:
    id: str
    vault: Vault
    exceptions: set[bytes] = field(default_factory=set)  # HMACs, not values
    pending: dict[str, Pending] = field(default_factory=dict)


@dataclass
class Review:
    rejected: set[int] = field(default_factory=set)  # indexes into the detected spans
    added: list[str] = field(default_factory=list)   # extra strings the user wants hidden


class Pipeline:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.engine = DetectionEngine(settings)
        self.audit = AuditLogger(settings.db_url)
        self.sessions: dict[str, UserSession] = {}

    def adapter(self) -> BackendAdapter | None:
        """None means copy-paste mode, which has no network code."""
        if self.settings.backend == "copy_paste":
            return None
        if self.settings.backend == "ollama":
            return OllamaAdapter(self.settings.ollama_url, self.settings.ollama_model)
        raise ValueError(f"Unknown backend: {self.settings.backend}")

    def new_session(self) -> str:
        sid = secrets.token_urlsafe(16)
        self.sessions[sid] = UserSession(sid, Vault(self.settings.vault_ttl_seconds))
        self.audit.session(sid, self.settings.backend)
        return sid

    def end_session(self, sid: str) -> None:
        self._session(sid).vault.clear()
        del self.sessions[sid]

    def _session(self, sid: str) -> UserSession:
        if sid not in self.sessions:
            raise NotFound("Unknown or ended session")
        return self.sessions[sid]

    def _pending(self, session: UserSession, message_id: str) -> Pending:
        if message_id not in session.pending:
            raise NotFound("This message was already sent or does not exist. Analyze it again.")
        return session.pending[message_id]

    def analyze(self, sid: str, text: str) -> tuple[str, Pending]:
        session = self._session(sid)
        text = normalize(text)
        spans, warnings = self.engine.detect(text)
        spans = [s for s in spans if session.vault.digest(text[s.start:s.end]) not in session.exceptions]
        message_id = secrets.token_urlsafe(8)
        session.pending[message_id] = Pending(text, spans, warnings)
        return message_id, session.pending[message_id]

    def preview(self, sid: str, message_id: str, review: Review) -> tuple[str, list[tuple[Span, str]], list[Span]]:
        """Apply the user's decisions. Returns (redacted, mapping, user_added_spans)."""
        session = self._session(sid)
        pending = self._pending(session, message_id)
        kept = [s for i, s in enumerate(pending.spans) if i not in review.rejected]
        added: list[Span] = []
        for value in review.added:
            value = normalize(value)
            if not value.strip():
                continue
            for m in re.finditer(re.escape(value), pending.text):
                added.append(Span(m.start(), m.end(), "CUSTOM", 1.0, ("user",)))
        # User additions absorb any detection they overlap, so spans never collide
        final: list[Span] = []
        for span in sorted(kept + added, key=lambda s: s.start):
            if final and span.start < final[-1].end:
                prev = final[-1]
                label = prev.label if prev.end >= span.end else "CUSTOM"
                final[-1] = Span(prev.start, max(prev.end, span.end), label, max(prev.score, span.score),
                                 tuple(sorted(set(prev.detectors + span.detectors))))
            else:
                final.append(span)
        redacted, mapping = redact(pending.text, final, session.vault)
        return redacted, mapping, added

    def approve(self, sid: str, message_id: str, review: Review) -> str:
        """The only way to obtain an outgoing prompt (FR-15). Consumes the pending message."""
        session = self._session(sid)
        pending = self._pending(session, message_id)
        redacted, mapping, added = self.preview(sid, message_id, review)
        rows = []
        for i, s in enumerate(pending.spans):
            rejected = i in review.rejected
            if rejected:
                session.exceptions.add(session.vault.digest(pending.text[s.start:s.end]))  # FR-18
            rows.append(self._event(sid, s, "kept" if rejected else "redacted",
                                    "rejected" if rejected else "approved"))
        rows += [self._event(sid, s, "redacted", "added") for s in added]
        self.audit.events(rows)
        del session.pending[message_id]
        return redacted

    @staticmethod
    def _event(sid: str, s: Span, action: str, decision: str) -> dict:
        return {"session_id": sid, "detectors": ",".join(s.detectors), "span_type": s.label,
                "confidence": s.score, "action": action, "user_decision": decision}

    def restore(self, sid: str, response: str) -> tuple[str, list[str]]:
        return restore(response, self._session(sid).vault)
