"""Knowledge ingestion (§7 RAG "Ingestion").

Original file in Storage → text per page (PDF text layer, OCR fallback) →
repeated header/footer lines removed → structure-aware chunks → embeddings
(when Gemini is configured; otherwise NULL and keyword search only) → kb_chunks.
"""

from __future__ import annotations

import logging
import uuid
from collections import Counter

import pymupdf
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.models import KbChunk, KbDocument
from app.integrations.storage import get_storage

from .chunker import chunk_pages
from .retriever import EmbeddingUnavailable, get_embedder

log = logging.getLogger("helabill.rag")


def extract_pages(data: bytes, filename: str, settings: Settings) -> list[tuple[int | None, str]]:
    name = filename.lower()
    if name.endswith((".md", ".txt")):
        return [(None, data.decode("utf-8"))]
    pages: list[tuple[int | None, str]] = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for index, page in enumerate(doc):
            pages.append((index + 1, page.get_text("text", sort=True)))
    if sum(len(t.strip()) for _, t in pages) < 50 * max(1, len(pages)):
        # Probably scanned: try OCR page by page if Tesseract is installed.
        from app.documents.pages import render_page_png
        from app.ocr.tesseract import OcrUnavailable, TesseractEngine

        try:
            engine = TesseractEngine(settings, {"crop": False, "deskew": True})
        except OcrUnavailable:
            return pages
        ocr_pages: list[tuple[int | None, str]] = []
        for number, _ in pages:
            assert number is not None
            words = engine.recognise(render_page_png(data, number), number)
            ocr_pages.append((number, " ".join(w.text for w in words)))
        return ocr_pages
    return pages


def strip_repeated_lines(pages: list[tuple[int | None, str]]) -> list[tuple[int | None, str]]:
    """Remove lines (headers/footers) that appear on more than half of the pages."""
    if len(pages) < 3:
        return pages
    counts: Counter[str] = Counter()
    for _, text in pages:
        counts.update({line.strip() for line in text.splitlines() if line.strip()})
    repeated = {line for line, n in counts.items() if n > len(pages) / 2 and len(line) < 120}
    return [
        (page, "\n".join(ln for ln in text.splitlines() if ln.strip() not in repeated))
        for page, text in pages
    ]


async def ingest_document(
    session: AsyncSession, kb_document_id: uuid.UUID, settings: Settings
) -> int:
    document = await session.get(KbDocument, kb_document_id)
    if document is None or document.storage_path is None:
        raise ValueError("knowledge document or its file is missing")
    data = await get_storage(settings).get(document.storage_path)
    pages = strip_repeated_lines(extract_pages(data, document.storage_path, settings))
    chunks = chunk_pages(pages)
    vectors: list[list[float] | None] = [None] * len(chunks)
    embedder = get_embedder(settings)
    if embedder is not None and chunks:
        try:
            embedded = await embedder.embed([c.content for c in chunks], task="RETRIEVAL_DOCUMENT")
            vectors = list(embedded)
        except EmbeddingUnavailable:
            log.warning("embeddings unavailable; storing chunks for keyword search only")
    await session.execute(delete(KbChunk).where(KbChunk.kb_document_id == document.id))
    for index, (chunk, vector) in enumerate(zip(chunks, vectors, strict=True)):
        session.add(
            KbChunk(
                kb_document_id=document.id,
                chunk_index=index,
                page_from=chunk.page_from,
                page_to=chunk.page_to,
                section=chunk.section,
                content=chunk.content,
                token_count=chunk.token_count,
                embedding=vector,
            )
        )
    document.status = "ingested" if chunks else "failed"
    await session.commit()
    return len(chunks)
