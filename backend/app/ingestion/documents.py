"""PDF / DOCX / image text extraction, entirely in memory (FR-2, FR-4, HI-3)."""
import io
from dataclasses import dataclass, field

import pymupdf
from docx import Document
from docx.table import Table

from .image import ocr_image
from .text import normalize

OCR_WARNING = "Text was read with OCR. Check it carefully, especially keys and passwords."


@dataclass
class Segment:
    start: int
    end: int
    location: str  # "page 2", "paragraph 5", "table 1 row 2"


@dataclass
class Extracted:
    text: str
    segments: list[Segment] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _join(parts: list[tuple[str, str]], warnings: list[str]) -> Extracted:
    out, segments, pos = [], [], 0
    for location, raw in parts:
        chunk = normalize(raw).strip()
        if not chunk:
            continue
        segments.append(Segment(pos, pos + len(chunk), location))
        out.append(chunk)
        pos += len(chunk) + 1
    return Extracted("\n".join(out), segments, warnings)


def extract_pdf(data: bytes) -> Extracted:
    parts, warnings = [], []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for number, page in enumerate(doc, 1):
            content = page.get_text()
            if not content.strip():  # scanned page
                content = ocr_image(page.get_pixmap(dpi=200).tobytes("png")).text
                warnings.append(f"Page {number}: {OCR_WARNING}")
            elif page.get_images():
                warnings.append(f"Page {number} contains images. Text inside them was NOT scanned.")
            parts.append((f"page {number}", content))
    return _join(parts, warnings)


def extract_docx(data: bytes) -> Extracted:
    doc = Document(io.BytesIO(data))
    parts = []
    for section in doc.sections:
        parts += [("header", p.text) for p in section.header.paragraphs]
    paragraph = table = 0
    for block in doc.iter_inner_content():
        if isinstance(block, Table):
            table += 1
            for r, row in enumerate(block.rows, 1):
                parts.append((f"table {table} row {r}", " | ".join(c.text for c in row.cells)))
        else:
            paragraph += 1
            parts.append((f"paragraph {paragraph}", block.text))
    for section in doc.sections:
        parts += [("footer", p.text) for p in section.footer.paragraphs]
    warnings = ["Comments, footnotes, text boxes and images in Word files are not extracted."]
    return _join(parts, warnings)


def extract_image(data: bytes) -> Extracted:
    return _join([("image", ocr_image(data).text)], [OCR_WARNING])


def extract(filename: str, data: bytes) -> Extracted:
    name = filename.lower()

    if name.endswith(".pdf"):
        return extract_pdf(data)

    if name.endswith(".docx"):
        return extract_docx(data)

    if name.endswith((
        ".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif",
        ".tif", ".tiff", ".heic", ".heif", ".avif"
    )):
        return extract_image(data)

    raise ValueError("Only PDF, Word and image files are supported")
