"""Run once while online, from the backend folder: python scripts/download_models.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from faster_whisper import download_model  # noqa: E402

from app.config import settings  # noqa: E402

download_model(settings.whisper_model)
print(f"Speech model '{settings.whisper_model}' is ready.")
