"""Decoding is real; the Whisper model is replaced by a stand-in."""
import io
import math
import struct
import wave
from types import SimpleNamespace as NS

import pytest

from app.ingestion.audio import AudioError, ModelMissing, Transcriber


def tone(seconds=1.0, rate=44100) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"".join(struct.pack("<hh", *[int(3000 * math.sin(i / 10))] * 2)
                               for i in range(int(rate * seconds))))
    return buffer.getvalue()


def test_resamples_to_16k_mono():
    samples = Transcriber("base", 10).decode(tone())
    assert samples.ndim == 1 and abs(len(samples) - 16000) < 200


@pytest.mark.parametrize("data", [b"not audio", tone(3)])
def test_rejects_bad_or_long_audio(data):
    with pytest.raises(AudioError):
        Transcriber("base", 2).decode(data)


def test_transcript_with_timestamps():
    transcriber = Transcriber("base", 10)
    word = NS(start=0.0, end=0.5, word=" hello")
    transcriber._model = NS(transcribe=lambda *a, **k: ([NS(text=" hello", words=[word])], None))
    result = transcriber.transcribe(tone())
    assert result.text == "hello" and result.words[0].end == 0.5


def test_missing_model_is_reported():
    with pytest.raises(ModelMissing):
        Transcriber("/no/such/model", 10).transcribe(tone())
