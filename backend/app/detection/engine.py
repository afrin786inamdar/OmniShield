import logging

from ..config import Settings
from .base import Detector, Span
from .entropy_detector import EntropyDetector
from .fusion import fuse
from .ner_detector import NERDetector
from .regex_detector import RegexDetector

log = logging.getLogger("omnishield")


class DetectionEngine:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.detectors: list[Detector] = [RegexDetector(), EntropyDetector()]
        self.unavailable: list[str] = []
        try:
            self.detectors.append(NERDetector(settings.spacy_model))
        except Exception as exc:
            log.warning("NER unavailable: %s", type(exc).__name__)
            self.unavailable.append("ner")

    def detect(self, text: str) -> tuple[list[Span], list[str]]:
        """Returns (spans, warnings). One failing detector does not stop the others."""
        spans: list[Span] = []
        warnings = [f"The {n} detector is not available, so coverage is reduced." for n in self.unavailable]
        for detector in self.detectors:
            try:
                spans += detector.detect(text)
            except Exception as exc:
                # Never log the exception message: it may contain input text (SEC-2)
                log.error("%s detector failed: %s", detector.name, type(exc).__name__)
                warnings.append(f"The {detector.name} detector failed, so coverage is reduced.")
        return fuse(spans, self.settings.thresholds, self.settings.default_threshold), warnings
