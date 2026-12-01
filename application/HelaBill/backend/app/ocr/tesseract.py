"""OCR engine interface and Tesseract adapter (§5 stage 5).

Uses ``image_to_data`` to keep per-word confidence and boxes. One page at a
time with a per-page timeout keeps memory inside the free server's 512 MB.
"""

from __future__ import annotations

import functools
import logging
import unicodedata
from typing import Protocol

import pytesseract

from app.core.config import Settings
from app.documents.pages import Word

from .preprocess import preprocess

log = logging.getLogger("helabill.ocr")


class OcrUnavailable(Exception):
    """Tesseract is not installed or not reachable."""


class OcrEngine(Protocol):
    name: str

    def version(self) -> str: ...
    def recognise(self, image: bytes, page: int) -> list[Word]: ...


@functools.lru_cache(maxsize=4)
def _probe(cmd: str) -> tuple[str, tuple[str, ...]] | None:
    if cmd:
        pytesseract.pytesseract.tesseract_cmd = cmd
    try:
        version = str(pytesseract.get_tesseract_version())
        languages = tuple(pytesseract.get_languages(config=""))
    except (pytesseract.TesseractNotFoundError, OSError, RuntimeError):
        return None
    return version, languages


def tesseract_available(settings: Settings) -> bool:
    return _probe(settings.tesseract_cmd) is not None


class TesseractEngine:
    name = "tesseract"

    def __init__(self, settings: Settings, preprocess_steps: dict[str, bool] | None = None) -> None:
        probe = _probe(settings.tesseract_cmd)
        if probe is None:
            raise OcrUnavailable("Tesseract is not installed")
        self._version, installed = probe
        wanted = [lang for lang in settings.ocr_languages.split("+") if lang]
        langs = [lang for lang in wanted if lang in installed] or ["eng"]
        if len(langs) < len(wanted):
            log.warning("some OCR languages are not installed; using %s", "+".join(langs))
        self.languages = "+".join(langs)
        self.timeout = settings.ocr_page_timeout_seconds
        self.steps = preprocess_steps

    def version(self) -> str:
        return f"tesseract {self._version} ({self.languages})"

    def recognise(self, image: bytes, page: int) -> list[Word]:
        prepared = preprocess(image, self.steps)
        try:
            data = pytesseract.image_to_data(
                prepared.image,
                lang=self.languages,
                config="--psm 6",
                output_type=pytesseract.Output.DICT,
                timeout=self.timeout,
            )
        except RuntimeError as exc:  # pytesseract raises RuntimeError on timeout
            raise TimeoutError("OCR timed out") from exc
        words: list[Word] = []
        for i, text in enumerate(data["text"]):
            conf = float(data["conf"][i])
            if not text.strip() or conf < 0:
                continue
            left, top = data["left"][i], data["top"][i]
            right, bottom = left + data["width"][i], top + data["height"][i]
            x0, y0 = prepared.to_original(left, top)
            x1, y1 = prepared.to_original(right, bottom)
            words.append(
                Word(
                    text=unicodedata.normalize("NFC", text.strip()),
                    x0=min(x0, x1),
                    y0=min(y0, y1),
                    x1=max(x0, x1),
                    y1=max(y0, y1),
                    page=page,
                    page_width=prepared.original_width,
                    page_height=prepared.original_height,
                    conf=conf,
                )
            )
        return words
