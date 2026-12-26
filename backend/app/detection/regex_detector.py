"""Known secret formats and structured PII (FR-7). Group 'v' marks the sensitive part."""
import re

from .base import Detector, Span


def _luhn(value: str) -> bool:
    digits = [int(c) for c in value if c.isdigit()]
    total = sum(d if i % 2 == 0 else (d * 2 - 9 if d > 4 else d * 2) for i, d in enumerate(reversed(digits)))
    return 13 <= len(digits) <= 19 and total % 10 == 0


# Obvious dummy values that should not be flagged
BENIGN = re.compile(
    r"(?i)^(x+|\*+|\.+|<.*>|\$\{.*\}|\{\{.*\}\}|your[_\-].*|change[_\-]?me|example|dummy|placeholder|"
    r"none|null|true|false|os\.environ.*|process\.env.*)$"
)

_PATTERNS: list[tuple[str, str, float, int]] = [
    ("PRIVATE_KEY", r"-----BEGIN [A-Z ]*PRIVATE KEY-----(?:[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----|[\s\S]*)", 0.99, 0),
    ("API_KEY", r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b", 0.99, 0),
    ("API_KEY", r"\bsk-(?:proj-|ant-)?[A-Za-z0-9_\-]{20,}", 0.99, 0),
    ("API_KEY", r"\bAIza[0-9A-Za-z_\-]{35}", 0.99, 0),
    ("API_KEY", r"\b(?:sk|rk)_(?:live|test)_[0-9a-zA-Z]{16,}\b", 0.99, 0),
    ("TOKEN", r"\bgh[pousr]_[A-Za-z0-9]{36,}\b", 0.99, 0),
    ("TOKEN", r"\bgithub_pat_[A-Za-z0-9_]{40,}\b", 0.99, 0),
    ("TOKEN", r"\bxox[abprs]-[A-Za-z0-9\-]{10,}", 0.99, 0),
    ("TOKEN", r"\beyJ[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}\.[A-Za-z0-9_\-]{8,}", 0.95, 0),
    ("TOKEN", r"(?i)\bbearer\s+(?P<v>[A-Za-z0-9_\-\.=+/]{20,})", 0.9, 0),
    ("PASSWORD", r"\b[a-z][a-z0-9+.\-]*://[^\s:/@]+:(?P<v>[^\s@/]+)@", 0.95, 0),
    # key = "value", "password": "value", DB_PASSWORD=value
    ("PASSWORD", r"(?i)(?:password|passwd|pwd)[\"']?\s*[:=]\s*(?:\"(?P<v>[^\"\n]{3,})\"|'(?P<v2>[^'\n]{3,})'|(?P<v3>[^\s\"',;()]{4,}(?<![.?])))", 0.85, 0),
    ("API_KEY", r"(?i)(?:api[_\-]?key|secret(?:[_\-]?key)?|access[_\-]?key|auth[_\-]?token|client[_\-]?secret|token)[\"']?\s*[:=]\s*(?:\"(?P<v>[^\"\n]{6,})\"|'(?P<v2>[^'\n]{6,})'|(?P<v3>[A-Za-z0-9_\-\.+/=]{8,}))", 0.85, 0),
    # "my password is ..." (typed or dictated). A digit or symbol is required to skip ordinary words
    ("PASSWORD", r"(?i)\b(?:password|passcode)\s+is\s+(?P<v>(?=\S*[\d@#$%^&*!])[^\s,;]{4,}(?<![.?]))", 0.85, 0),
    # Dictated addresses: "rahul at example dot com"
    # Self-introductions: the wording shows it is a name, even if the language model reads it as a place
    ("PERSON", r"\b(?i:my name is|i am called)\s+(?!(?i:a|an|the|not)\b)(?P<v>[A-Za-z][a-z\-]+(?:[ \t]+[A-Z][a-z\-]+){0,2})", 0.9, 0),
    ("EMAIL", r"(?i)\b[a-z0-9_]+(?: dot [a-z0-9_]+)* at [a-z0-9\-]+(?: dot [a-z0-9\-]+)* dot (?:com|in|org|net|edu)\b", 0.8, 0),
    ("EMAIL", r"\b[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}\b", 0.97, 0),
    ("PHONE", r"(?<![\w.])(?:\+91[\s\-]?)?[6-9]\d{4}[\s\-]?\d{5}(?![\w.])", 0.8, 0),
    ("PHONE", r"(?<![\w.])\+(?!91)\d{1,3}[\s\-]?(?:\(\d{2,4}\)[\s\-]?)?\d{3,4}[\s\-]?\d{3,4}(?![\w.])", 0.8, 0),
    ("AADHAAR", r"(?<![\w\-])[2-9]\d{3}[\s\-]?\d{4}[\s\-]?\d{4}(?![\w\-])", 0.75, 0),
    ("PAN", r"\b[A-Z]{3}[ABCFGHJLPT][A-Z]\d{4}[A-Z]\b", 0.9, 0),
    ("CREDIT_CARD", r"(?<![\w\-])\d(?:[ \-]?\d){12,18}(?![\w\-])", 0.95, 0),
    ("IP_ADDRESS", r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b", 0.6, 0),
]


class RegexDetector(Detector):
    name = "regex"

    def __init__(self) -> None:
        self.patterns = [(label, re.compile(p), score) for label, p, score, _ in _PATTERNS]

    def detect(self, text: str) -> list[Span]:
        found = []
        for label, pattern, score in self.patterns:
            for match in pattern.finditer(text):
                group = next((g for g in ("v", "v2", "v3") if match.groupdict().get(g) is not None), 0)
                value = match.group(group)
                if BENIGN.match(value) or (label == "CREDIT_CARD" and not _luhn(value)):
                    continue
                if value in ("127.0.0.1", "0.0.0.0"):
                    continue
                found.append(self.span(match.start(group), match.end(group), label, score))
        return found