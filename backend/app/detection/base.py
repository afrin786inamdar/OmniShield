from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class Span:
    start: int
    end: int
    label: str
    score: float
    detectors: tuple[str, ...]


class Detector(ABC):
    name: str

    @abstractmethod
    def detect(self, text: str) -> list[Span]: ...

    def span(self, start: int, end: int, label: str, score: float) -> Span:
        return Span(start, end, label, score, (self.name,))
