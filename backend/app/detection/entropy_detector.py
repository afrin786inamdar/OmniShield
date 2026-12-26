"""Shannon entropy for random-looking strings with no known format (FR-8)."""
import math
import re
from collections import Counter

from .base import Detector, Span

# "/" and "." are excluded so that URLs and file paths are split into short pieces
CANDIDATE = re.compile(r"[A-Za-z0-9_\-+=!@#$%^&*]{16,}")


def shannon_entropy(value: str) -> float:
    n = len(value)
    return -sum(c / n * math.log2(c / n) for c in Counter(value).values()) if n else 0.0


class EntropyDetector(Detector):
    name = "entropy"

    def detect(self, text: str) -> list[Span]:
        found = []
        for match in CANDIDATE.finditer(text):
            # NAME=value: score only the value
            raw = match.group()
            offset = raw.find("=") + 1 if 0 < raw.find("=") < len(raw.rstrip("=")) else 0
            value = raw[offset:]
            classes = sum(bool(re.search(p, value)) for p in (r"[a-z]", r"[A-Z]", r"\d"))
            entropy = shannon_entropy(value)
            # Requiring mixed classes and a digit skips long identifiers and words
            if len(value) < 16 or classes < 3 or entropy < 3.5:
                continue
            score = min(0.85, 0.55 + (entropy - 3.5) * 0.2)
            found.append(self.span(match.start() + offset, match.end(), "SECRET", round(score, 2)))
        return found
