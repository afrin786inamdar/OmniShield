"""Merge overlapping detections into one confidence score per span (FR-10)."""
from .base import Span

# When detectors disagree on the type, the more specific label wins
PRIORITY = ["PRIVATE_KEY", "API_KEY", "TOKEN", "PASSWORD", "EMAIL", "CREDIT_CARD", "AADHAAR", "PAN",
            "PHONE", "IP_ADDRESS", "SECRET", "PERSON", "ADDRESS"]


def _merge(group: list[Span]) -> Span:
    # Noisy-OR over the best score of each detector: agreement raises confidence
    best: dict[str, float] = {}
    for s in group:
        for d in s.detectors:
            best[d] = max(best.get(d, 0.0), s.score)
    miss = 1.0
    for score in best.values():
        miss *= 1 - score
    label = min((s.label for s in group), key=PRIORITY.index)
    return Span(min(s.start for s in group), max(s.end for s in group), label,
                round(1 - miss, 3), tuple(sorted(best)))


def fuse(spans: list[Span], thresholds: dict[str, float], default: float) -> list[Span]:
    groups: list[list[Span]] = []
    end = -1
    for span in sorted(spans, key=lambda s: (s.start, s.end)):
        if groups and span.start < end:
            groups[-1].append(span)
        else:
            groups.append([span])
        end = max(end, span.end)
    merged = [_merge(g) for g in groups]
    return [s for s in merged if s.score >= thresholds.get(s.label, default)]
