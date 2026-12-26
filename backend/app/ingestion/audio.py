"""Offline speech-to-text with faster-whisper, entirely in memory (FR-3, HI-1)."""
import io
import threading
from dataclasses import dataclass, field

from .text import normalize

SAMPLE_RATE = 16000


class AudioError(ValueError):
    pass


class ModelMissing(RuntimeError):
    pass


@dataclass
class Word:
    start: float
    end: float
    text: str


@dataclass
class Transcript:
    text: str
    words: list[Word] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


class Transcriber:
    def __init__(self, model_name: str, max_seconds: int) -> None:
        self.model_name, self.max_seconds = model_name, max_seconds
        self._model = None
        self._lock = threading.Lock()

    def _load(self):
        if self._model is None:
            from faster_whisper import WhisperModel
            try:
                # local_files_only: never download while the app is running
                self._model = WhisperModel(self.model_name, device="cpu", compute_type="int8", local_files_only=True)
            except Exception as exc:
                raise ModelMissing("The speech model is not available. Run 'python scripts/download_models.py' "
                                   "once while online.") from exc
        return self._model

    def decode(self, data: bytes):
        """Any common format -> 16 kHz mono samples."""
        from faster_whisper.audio import decode_audio
        try:
            samples = decode_audio(io.BytesIO(data), sampling_rate=SAMPLE_RATE)
        except Exception as exc:
            raise AudioError("Could not read this audio file") from exc
        if not len(samples):
            raise AudioError("The recording is empty")
        if len(samples) > self.max_seconds * SAMPLE_RATE:
            raise AudioError(f"Audio is longer than {self.max_seconds} seconds")
        return samples

    def transcribe(self, data: bytes) -> Transcript:
        samples = self.decode(data)
        with self._lock:  # one transcription at a time
            segments, _ = self._load().transcribe(samples, language="en", word_timestamps=True, vad_filter=True)
            segments = list(segments)
        words = [Word(round(w.start, 2), round(w.end, 2), w.word.strip()) for s in segments for w in s.words or []]
        text = normalize(" ".join(s.text.strip() for s in segments)).strip()
        warnings = ["Check the transcript: speech recognition can mishear passwords and keys."] if text else \
            ["No speech was recognised."]
        return Transcript(text, words, warnings)
