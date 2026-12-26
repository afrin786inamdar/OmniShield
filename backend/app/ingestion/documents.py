"""PDF / DOCX text extraction, entirely in memory (FR-2, HI-3)."""
import io
from dataclasses import dataclass, field

import pymupdf
from docx import Document
from docx.table import Table

from .text import normalize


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
            if page.get_images():
                warnings.append(f"Page {number} contains images. Text inside them was NOT scanned (OCR is Phase 2).")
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


def extract(filename: str, data: bytes) -> Extracted:
    name = filename.lower()
    if name.endswith(".pdf"):
        return extract_pdf(data)
    if name.endswith(".docx"):
        return extract_docx(data)
    raise ValueError("Only .pdf and .docx files are supported")
