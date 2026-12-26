import re

from ..detection.base import Span
from ..vault.vault import Vault

PLACEHOLDER = re.compile(r"<[A-Z_]+_\d+>")


def redact(text: str, spans: list[Span], vault: Vault) -> tuple[str, list[tuple[Span, str]]]:
    """Replace non-overlapping spans with placeholders. Returns (redacted, [(span, placeholder)])."""
    reserved = frozenset(PLACEHOLDER.findall(text))  # placeholders the user typed themselves
    out, mapping, pos = [], [], 0
    for span in sorted(spans, key=lambda s: s.start):
        placeholder = vault.put(span.label, text[span.start:span.end], reserved)
        out += [text[pos:span.start], placeholder]
        mapping.append((span, placeholder))
        pos = span.end
    out.append(text[pos:])
    return "".join(out), mapping
