"""Embeddings and hybrid retrieval (§7 RAG: Embedding, Retrieval, No-answer rule).

Hybrid = top 20 by vector (cosine, HNSW) + top 20 by Postgres full-text →
reciprocal-rank fusion (k = 60) → top 6. Without a Gemini key the vector leg is
skipped and retrieval is keyword-only (reported as ``mode="keyword"``).
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass
from datetime import date
from typing import Any, Protocol, cast

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings

log = logging.getLogger("helabill.rag")
RRF_K = 60
# English filler words plus words that appear in almost every electricity document; the
# 'simple' text-search configuration has no stopword list of its own.
STOPWORDS = frozenset(
    """
a an and are as at be by can could did do does for from had has have how i if in into is it
its me my of on or our so than that the their them then there these they this to was we were
what when where which who why will with would you your about after also any been being more
most much should some such very electricity bill bills helabill sri lanka lankan
""".split()
)
TOP_EACH = 20
TOP_FINAL = 6


class EmbeddingUnavailable(Exception):
    pass


class Embedder(Protocol):
    async def embed(self, texts: list[str], *, task: str) -> list[list[float]]: ...


class GeminiEmbedder:
    """``gemini-embedding-001`` at 768 dimensions (§2 P2). Vectors are L2-normalised
    because truncated Matryoshka embeddings are not unit length."""

    def __init__(self, settings: Settings) -> None:
        if not settings.embeddings_configured:
            raise EmbeddingUnavailable("GEMINI_API_KEY is not configured")
        from google import genai

        self._client = genai.Client(api_key=settings.gemini_api_key.get_secret_value())
        self._model = settings.gemini_embed_model
        self._dim = settings.gemini_embed_dim

    async def embed(self, texts: list[str], *, task: str) -> list[list[float]]:
        from google.genai import types

        vectors: list[list[float]] = []
        for start in range(0, len(texts), 50):
            try:
                response = await self._client.aio.models.embed_content(
                    model=self._model,
                    contents=cast(Any, texts[start : start + 50]),
                    config=types.EmbedContentConfig(
                        task_type=task, output_dimensionality=self._dim
                    ),
                )
            except Exception as exc:  # network, quota, auth: all mean "unavailable now"
                raise EmbeddingUnavailable(type(exc).__name__) from exc
            for item in response.embeddings or []:
                values = list(item.values or [])
                norm = math.sqrt(sum(v * v for v in values)) or 1.0
                vectors.append([v / norm for v in values])
        return vectors


def get_embedder(settings: Settings) -> Embedder | None:
    try:
        return GeminiEmbedder(settings)
    except EmbeddingUnavailable:
        return None


@dataclass
class Retrieved:
    chunk_id: int
    document_id: str
    title: str
    publisher: str
    url: str
    published_on: date | None
    page: int | None
    section: str | None
    content: str
    score: float
    doc_type: str

    def snippet(self, length: int = 280) -> str:
        flat = " ".join(self.content.split())
        return flat if len(flat) <= length else flat[: length - 1].rsplit(" ", 1)[0] + "…"


def rrf(rankings: list[list[int]], k: int = RRF_K) -> dict[int, float]:
    """Reciprocal-rank fusion: score(d) = Σ 1 / (k + rank)."""
    scores: dict[int, float] = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item] = scores.get(item, 0.0) + 1.0 / (k + rank)
    return scores


_FILTERS = """
  d.status = 'ingested'
  and (cast(:lang as text) is null or d.language = cast(:lang as lang))
  and (cast(:as_of as date) is null
       or ((d.effective_from is null or d.effective_from <= cast(:as_of as date))
           and (d.effective_to is null or d.effective_to > cast(:as_of as date))))
"""


async def retrieve(
    session: AsyncSession,
    query: str,
    *,
    embedder: Embedder | None,
    language: str | None = None,
    as_of: date | None = None,
    top: int = TOP_FINAL,
) -> tuple[list[Retrieved], str]:
    params: dict[str, Any] = {"q": query, "lang": language, "as_of": as_of, "n": TOP_EACH}
    keyword = await session.execute(
        text(f"""
        select c.id from kb_chunks c join kb_documents d on d.id = c.kb_document_id
        where {_FILTERS} and c.tsv @@ websearch_to_tsquery('simple', :q)
        order by ts_rank_cd(c.tsv, websearch_to_tsquery('simple', :q)) desc
        limit :n"""),
        params,
    )
    rankings = [[row[0] for row in keyword.all()]]
    # If the AND-style query found nothing, fall back to OR across the meaningful words,
    # keeping only chunks that match at least two distinct terms (one shared word such as
    # "rate" is not evidence that the question is answerable).
    if not rankings[0]:
        words = list(
            dict.fromkeys(
                w.lower()
                for w in "".join(ch if ch.isalnum() else " " for ch in query).split()
                if len(w) > 2 and w.lower() not in STOPWORDS
            )
        )[:12]
        if words:
            needed = min(2, len(words))
            matched = " + ".join(
                f"(c.tsv @@ to_tsquery('simple', :t{i}))::int" for i in range(len(words))
            )
            for i, word in enumerate(words):
                params[f"t{i}"] = word
            params["oq"] = " | ".join(words)
            params["needed"] = needed
            loose = await session.execute(
                text(f"""
                select c.id from kb_chunks c join kb_documents d on d.id = c.kb_document_id
                where {_FILTERS} and c.tsv @@ to_tsquery('simple', :oq)
                  and ({matched}) >= :needed
                order by ts_rank_cd(c.tsv, to_tsquery('simple', :oq)) desc
                limit :n"""),
                params,
            )
            rankings = [[row[0] for row in loose.all()]]
    mode = "keyword"
    if embedder is not None:
        try:
            vector = (await embedder.embed([query], task="RETRIEVAL_QUERY"))[0]
            params["v"] = "[" + ",".join(f"{x:.6f}" for x in vector) + "]"
            semantic = await session.execute(
                text(f"""
                select c.id from kb_chunks c join kb_documents d on d.id = c.kb_document_id
                where {_FILTERS} and c.embedding is not null
                order by c.embedding <=> cast(:v as vector)
                limit :n"""),
                params,
            )
            rankings.append([row[0] for row in semantic.all()])
            mode = "hybrid"
        except EmbeddingUnavailable:
            log.warning("query embedding unavailable; keyword-only retrieval")
    scores = rrf(rankings)
    best = sorted(scores, key=lambda cid: scores[cid], reverse=True)[:top]
    if not best:
        return [], mode
    rows = await session.execute(
        text("""
        select c.id, d.id, d.title, d.publisher, d.source_url, d.published_on, c.page_from,
               c.section, c.content, d.doc_type
        from kb_chunks c join kb_documents d on d.id = c.kb_document_id
        where c.id = any(:ids)"""),
        {"ids": best},
    )
    by_id = {
        r[0]: Retrieved(
            r[0], str(r[1]), r[2], r[3], r[4], r[5], r[6], r[7], r[8], scores[r[0]], r[9]
        )
        for r in rows.all()
    }
    return [by_id[cid] for cid in best if cid in by_id], mode
