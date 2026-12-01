"""Upload gate (§5 stage 2, §9 upload controls).

Detects the real type from magic bytes (never the file name), enforces size and
page limits, guards against decompression bombs and re-encodes images so EXIF
(including GPS) is stripped before anything is stored.
"""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass

import pymupdf
from PIL import Image, ImageOps

from app.core.errors import ApiError

MAX_IMAGE_PIXELS = 40_000_000  # ~ 8000 × 5000; larger images are rejected as bombs
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

MAGIC = {
    b"%PDF-": ("application/pdf", "pdf"),
    b"\xff\xd8\xff": ("image/jpeg", "jpg"),
    b"\x89PNG\r\n\x1a\n": ("image/png", "png"),
}


@dataclass(frozen=True)
class GatedFile:
    data: bytes  # bytes to store (re-encoded for images)
    mime_type: str
    extension: str
    sha256: str  # hash of the ORIGINAL upload, for duplicate detection
    size_bytes: int
    page_count: int


def sniff(data: bytes) -> tuple[str, str]:
    for magic, result in MAGIC.items():
        if data.startswith(magic):
            return result
    raise ApiError(415, "UNSUPPORTED_TYPE", "Upload a PDF, JPG or PNG file.")


def check_upload(data: bytes, *, max_bytes: int, max_pages: int) -> GatedFile:
    if not data:
        raise ApiError(422, "EMPTY_FILE", "The file is empty.")
    if len(data) > max_bytes:
        raise ApiError(
            413, "FILE_TOO_LARGE", "Files must be 10 MB or smaller.", {"max_bytes": max_bytes}
        )
    mime, ext = sniff(data)
    digest = hashlib.sha256(data).hexdigest()
    if mime == "application/pdf":
        pages = _pdf_pages(data)
        if pages > max_pages:
            raise ApiError(
                422,
                "TOO_MANY_PAGES",
                f"PDFs can have at most {max_pages} pages.",
                {"max_pages": max_pages, "pages": pages},
            )
        return GatedFile(data, mime, ext, digest, len(data), pages)
    stored = _reencode_image(data, mime)
    if len(stored) > max_bytes:
        raise ApiError(413, "FILE_TOO_LARGE", "Files must be 10 MB or smaller.")
    return GatedFile(stored, mime, ext, digest, len(stored), 1)


def _pdf_pages(data: bytes) -> int:
    try:
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            if doc.needs_pass:
                raise ApiError(422, "PDF_ENCRYPTED", "Password-protected PDFs are not supported.")
            return int(doc.page_count)
    except ApiError:
        raise
    except Exception as exc:  # PyMuPDF raises various types for corrupt files
        raise ApiError(422, "PDF_UNREADABLE", "This PDF could not be opened.") from exc


def _reencode_image(data: bytes, mime: str) -> bytes:
    try:
        with Image.open(io.BytesIO(data)) as img:
            img.verify()
        with Image.open(io.BytesIO(data)) as img:
            if img.width * img.height > MAX_IMAGE_PIXELS:
                raise ApiError(422, "IMAGE_TOO_LARGE", "The image has too many pixels.")
            upright = ImageOps.exif_transpose(img) or img
            out = io.BytesIO()
            if mime == "image/png":
                upright.save(out, format="PNG", optimize=True)
            else:
                upright.convert("RGB").save(out, format="JPEG", quality=90)
            return out.getvalue()
    except ApiError:
        raise
    except (Image.DecompressionBombError, OSError, SyntaxError, ValueError) as exc:
        raise ApiError(422, "IMAGE_UNREADABLE", "This image could not be read.") from exc
