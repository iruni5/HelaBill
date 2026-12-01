"""Per-page routing: PDF text layer vs OCR (§5 stage 3) and page rendering (stage 4).

A PDF page's text layer is *usable* only if all checks pass:
≥ 50 visible characters; < 5 % characters outside Latin/digits/punctuation/
Sinhala/Tamil; at least two known bill anchors (catches legacy non-Unicode
Sinhala fonts that extract as gibberish); not a full-page scan.
"""

from __future__ import annotations

import unicodedata
from dataclasses import dataclass, field

import pymupdf

BILL_ANCHORS = (
    "kwh",
    "units",
    "unit",
    "reading",
    "account",
    "tariff",
    "payable",
    "charge",
    "bill",
    "ඒකක",
    "කියවීම",
    "ගිණුම",
    "அலகு",
    "வாசிப்பு",
    "கணக்கு",
)
MIN_CHARS = 50
MAX_FOREIGN_RATIO = 0.05
RENDER_DPI = 300
MAX_RENDER_EDGE = 3500


@dataclass(frozen=True)
class Word:
    text: str
    x0: float
    y0: float
    x1: float
    y1: float
    page: int  # 1-based
    page_width: float
    page_height: float
    conf: float | None = None  # 0–100 for OCR words; None for a trusted text layer


@dataclass
class PageText:
    page: int
    words: list[Word]
    usable: bool
    reasons: list[str] = field(default_factory=list)
    width: float = 0
    height: float = 0


def _allowed(ch: str) -> bool:
    if ch.isspace() or ch.isascii():
        return True
    code = ord(ch)
    if 0x0D80 <= code <= 0x0DFF or 0x0B80 <= code <= 0x0BFF:  # Sinhala, Tamil
        return True
    if 0x00A0 <= code <= 0x024F:  # Latin-1 supplement + Latin extended
        return True
    return unicodedata.category(ch).startswith(("P", "S", "Z"))  # punctuation, symbols


def assess_text_layer(text: str, image_coverage: float) -> tuple[bool, list[str]]:
    """Return (usable, reasons-why-not)."""
    reasons: list[str] = []
    visible = [ch for ch in text if not ch.isspace()]
    if len(visible) < MIN_CHARS:
        reasons.append("too_few_characters")
    if visible:
        foreign = sum(1 for ch in visible if not _allowed(ch))
        if foreign / len(visible) >= MAX_FOREIGN_RATIO:
            reasons.append("unexpected_characters")
    lowered = text.lower()
    if sum(1 for anchor in BILL_ANCHORS if anchor in lowered) < 2:
        reasons.append("no_bill_anchors")
    if image_coverage > 0.8 and len(visible) < 200:
        reasons.append("full_page_scan")
    return (not reasons, reasons)


def pdf_pages(data: bytes) -> list[PageText]:
    pages: list[PageText] = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for index, page in enumerate(doc):
            rect = page.rect
            words = [
                Word(
                    text=unicodedata.normalize("NFC", w[4]),
                    x0=w[0],
                    y0=w[1],
                    x1=w[2],
                    y1=w[3],
                    page=index + 1,
                    page_width=rect.width,
                    page_height=rect.height,
                )
                for w in page.get_text("words")
            ]
            text = " ".join(w.text for w in words)
            usable, reasons = assess_text_layer(text, _image_coverage(page))
            pages.append(PageText(index + 1, words, usable, reasons, rect.width, rect.height))
    return pages


def _image_coverage(page: pymupdf.Page) -> float:
    area = page.rect.width * page.rect.height or 1
    covered = 0.0
    for info in page.get_image_info():
        x0, y0, x1, y1 = info["bbox"]
        covered = max(covered, max(0.0, x1 - x0) * max(0.0, y1 - y0))
    return covered / area


def render_page_png(data: bytes, page_number: int) -> bytes:
    """Render one PDF page at 300 DPI, long edge capped at 3500 px (§5 stage 4)."""
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        page = doc[page_number - 1]
        zoom = RENDER_DPI / 72
        long_edge = max(page.rect.width, page.rect.height) * zoom
        if long_edge > MAX_RENDER_EDGE:
            zoom *= MAX_RENDER_EDGE / long_edge
        pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=False)
        png: bytes = pixmap.tobytes("png")
        return png
