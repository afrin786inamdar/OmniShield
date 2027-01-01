"""Offline OCR for images and scanned PDF pages (FR-2, FR-4, FR-5).

The image and the recognised text stay in memory: Tesseract is fed through
stdin/stdout, so no temporary files are written.
"""
from __future__ import annotations

import io
import os
import shutil
import subprocess
import unicodedata
from dataclasses import asdict, dataclass

import cv2
import numpy as np
from PIL import Image, ImageOps
from pillow_heif import register_heif_opener

register_heif_opener()  # iPhone .heic photos
# Raster formats only: some other Pillow plugins run external programs.
FORMATS = ("PNG", "JPEG", "WEBP", "BMP", "GIF", "TIFF", "HEIF", "AVIF")

MAX_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 25_000_000


class OCRError(ValueError):
    """The input cannot be processed. The message is safe to show the user."""


@dataclass
class Word:
    text: str
    start: int                       # character offset in OCRResult.text
    end: int
    box: tuple[int, int, int, int]   # x, y, width, height in the ORIGINAL image
    confidence: float                # 0-100


@dataclass
class OCRResult:
    text: str
    words: list[Word]

    def boxes_for_span(self, start: int, end: int) -> list[tuple[int, int, int, int]]:
        """Image regions covered by a detected entity."""
        return [w.box for w in self.words if w.start < end and w.end > start]

    def to_dict(self) -> dict:
        return {"source_type": "image", "text": self.text,
                "words": [asdict(w) for w in self.words]}


def _tesseract_cmd() -> str:
    cmd = os.getenv("TESSERACT_CMD") or shutil.which("tesseract")
    windows_default = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
    if not cmd and os.path.exists(windows_default):
        cmd = windows_default
    if not cmd:
        raise RuntimeError("Tesseract not found. Install it or set TESSERACT_CMD.")
    return cmd


def _decode(data: bytes) -> np.ndarray:
    """Any still image Pillow can read, returned as 8-bit grayscale."""
    if not data:
        raise OCRError("Empty file.")
    if len(data) > MAX_BYTES:
        raise OCRError("Image is larger than 10 MB.")
    try:
        with Image.open(io.BytesIO(data), formats=FORMATS) as source:
            if source.width * source.height > MAX_PIXELS:
                raise OCRError("Image has too many pixels (limit 25 megapixels).")
            img = ImageOps.exif_transpose(source)          # rotated phone photos
            if img.mode.startswith("I;16"):
                img = Image.fromarray((np.asarray(img) // 257).astype(np.uint8))
            if img.mode in ("RGBA", "LA", "PA") or "transparency" in img.info:
                img = img.convert("RGBA")                  # flatten onto white
                img = Image.alpha_composite(Image.new("RGBA", img.size, "white"), img)
            return np.array(img.convert("L"))
    except OCRError:
        raise
    except Exception:
        raise OCRError("This file is not a supported image or is corrupt.") from None


def _skew_angle(gray: np.ndarray) -> float:
    """Projection-profile search: straight text lines give the sharpest row profile."""
    scale = min(1.0, 1000 / max(gray.shape))
    small = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
    ink = cv2.threshold(small, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)[1]
    h, w = ink.shape

    def score(angle: float) -> float:
        m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
        rows = cv2.warpAffine(ink, m, (w, h), flags=cv2.INTER_NEAREST).sum(axis=1, dtype=np.float64)
        return float(np.sum(np.diff(rows) ** 2))

    best = max(np.arange(-10, 10.1, 0.5), key=score)
    return float(best) if score(best) > 1.05 * score(0) else 0.0


def _preprocess(gray: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return the cleaned image and the 3x3 matrix mapping original -> cleaned."""
    if np.median(gray) < 127:                       # dark-mode screenshot
        gray = cv2.bitwise_not(gray)

    # Denoise only noisy photos: filtering clean screenshots blurs small text.
    residual = cv2.absdiff(gray, cv2.medianBlur(gray, 3))
    if residual.mean() > 4:
        gray = cv2.fastNlMeansDenoising(gray, None, 10, 7, 21)

    matrix = np.eye(3)
    angle = _skew_angle(gray)
    if angle:
        h, w = gray.shape
        m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1.0)
        cos, sin = abs(m[0, 0]), abs(m[0, 1])
        nw, nh = int(h * sin + w * cos), int(h * cos + w * sin)
        m[0, 2] += (nw - w) / 2
        m[1, 2] += (nh - h) / 2
        gray = cv2.warpAffine(gray, m, (nw, nh), flags=cv2.INTER_CUBIC,
                              borderMode=cv2.BORDER_REPLICATE)
        matrix = np.vstack([m, [0, 0, 1]])

    if max(gray.shape) < 2500:                      # screenshot text is small
        gray = cv2.resize(gray, None, fx=2, fy=2, interpolation=cv2.INTER_CUBIC)
        matrix = np.diag([2.0, 2.0, 1.0]) @ matrix
    return gray, matrix


def _run_tesseract(img: np.ndarray, lang: str) -> str:
    png = cv2.imencode(".png", img)[1].tobytes()
    try:
        proc = subprocess.run(
            [_tesseract_cmd(), "stdin", "stdout", "-l", lang, "--psm", "3", "tsv"],
            input=png, capture_output=True, timeout=30,
        )
    except subprocess.TimeoutExpired:
        raise OCRError("OCR took too long. Try a smaller image.") from None
    if proc.returncode != 0:
        raise RuntimeError("Tesseract failed: " + proc.stderr.decode(errors="replace")[:300])
    return proc.stdout.decode("utf-8", errors="replace")


def _to_original(box, inverse, width, height):
    x, y, w, h = box
    pts = np.array([[x, y, 1], [x + w, y, 1], [x, y + h, 1], [x + w, y + h, 1]]) @ inverse.T
    x0, y0 = np.clip(pts[:, :2].min(axis=0), 0, [width, height])
    x1, y1 = np.clip(pts[:, :2].max(axis=0), 0, [width, height])
    return int(x0), int(y0), int(round(x1 - x0)), int(round(y1 - y0))


def ocr_image(data: bytes, lang: str = "eng") -> OCRResult:
    gray = _decode(data)
    height, width = gray.shape
    cleaned, matrix = _preprocess(gray)
    inverse = np.linalg.inv(matrix)

    words: list[Word] = []
    text, previous = "", None
    for row in _run_tesseract(cleaned, lang).splitlines()[1:]:
        cols = row.split("\t")
        if len(cols) < 12 or cols[0] != "5" or not cols[11].strip():
            continue
        token = unicodedata.normalize("NFC", cols[11].strip())
        line = (cols[2], cols[3], cols[4])          # block, paragraph, line
        if previous is not None:
            text += " " if line == previous else "\n"
        previous = line
        start = len(text)
        text += token
        box = _to_original(tuple(map(int, cols[6:10])), inverse, width, height)
        words.append(Word(token, start, len(text), box, float(cols[10])))
    return OCRResult(text, words)


def ocr_scanned_pdf(data: bytes, lang: str = "eng") -> list[str]:
    """Text per page; OCR is used only on pages with no text layer (FR-2).

    A page that has some selectable text is not OCR'd, even if it also holds images.
    """
    import pymupdf

    pages = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for page in doc:
            text = page.get_text().strip()
            if not text:
                png = page.get_pixmap(dpi=200).tobytes("png")
                text = ocr_image(png, lang).text
            pages.append(unicodedata.normalize("NFC", text))
    return pages