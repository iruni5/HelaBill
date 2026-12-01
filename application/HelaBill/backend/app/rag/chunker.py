"""Structure-aware chunking (§7 RAG "Chunking").

Splits on headings and table boundaries, targets 350–700 tokens with a 60-token
overlap, and turns table rows into "row: column = value" lines so numbers stay
attached to their labels.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

TARGET_MIN = 350
TARGET_MAX = 700
OVERLAP = 60

_HEADING = re.compile(
    r"^(#{1,6}\s+.+|\d+(\.\d+)*\.?\s+[A-Z][^.]{2,80}|[A-Z][A-Z0-9 ,&/()-]{3,80})$"
)


def approx_tokens(text: str) -> int:
    """Cheap token estimate (~0.75 words per token for English; fine for sizing)."""
    return max(1, round(len(text.split()) * 4 / 3))


@dataclass(frozen=True)
class Chunk:
    content: str
    page_from: int | None
    page_to: int | None
    section: str | None
    token_count: int


@dataclass
class _Block:
    text: str
    page: int | None
    heading: bool = False


def table_to_lines(lines: list[str]) -> list[str]:
    """Convert a pipe/tab table into 'row: column = value' sentences."""
    rows = [[c.strip() for c in re.split(r"\s*\|\s*|\t", ln.strip().strip("|"))] for ln in lines]
    rows = [r for r in rows if any(r) and not all(set(c) <= set("-: ") for c in r)]
    if len(rows) < 2:
        return lines
    header, body = rows[0], rows[1:]
    out = []
    for row in body:
        label = row[0] if row else ""
        pairs = [
            f"{header[i] if i < len(header) else f'col{i}'} = {cell}"
            for i, cell in enumerate(row[1:], start=1)
            if cell
        ]
        out.append(f"{label}: " + "; ".join(pairs) if pairs else label)
    return out


def _flush(blocks: list[_Block], buffer: list[str], page: int | None, *, table: bool) -> None:
    if not buffer:
        return
    text = "\n".join(table_to_lines(list(buffer))) if table else " ".join(buffer).strip()
    blocks.append(_Block(text, page))
    buffer.clear()


def _blocks(pages: list[tuple[int | None, str]]) -> list[_Block]:
    blocks: list[_Block] = []
    for page, text in pages:
        table: list[str] = []
        paragraph: list[str] = []
        for raw in text.splitlines():
            line = raw.strip()
            if not line:
                _flush(blocks, paragraph, page, table=False)
                _flush(blocks, table, page, table=True)
                continue
            if line.count("|") >= 2 or "	" in raw:
                _flush(blocks, paragraph, page, table=False)
                table.append(line)
                continue
            _flush(blocks, table, page, table=True)
            if _HEADING.match(line) and len(line) < 90:
                _flush(blocks, paragraph, page, table=False)
                blocks.append(_Block(line.lstrip("# ").strip(), page, heading=True))
                continue
            paragraph.append(line)
        _flush(blocks, paragraph, page, table=False)
        _flush(blocks, table, page, table=True)
    return blocks


def chunk_pages(pages: list[tuple[int | None, str]]) -> list[Chunk]:
    chunks: list[Chunk] = []
    section: str | None = None
    current: list[_Block] = []

    def emit() -> None:
        if not current:
            return
        body = "\n".join(b.text for b in current if not b.heading or b.text != section)
        text = (f"{section}\n{body}" if section else body).strip()
        if not text:
            return
        pages_used = [b.page for b in current if b.page is not None]
        chunks.append(
            Chunk(
                text,
                min(pages_used) if pages_used else None,
                max(pages_used) if pages_used else None,
                section,
                approx_tokens(text),
            )
        )

    for block in _blocks(pages):
        if block.heading:
            # A new heading always closes the previous section, so chunks never mix
            # sections and every chunk's ``section`` is accurate.
            if current:
                emit()
                current = []
            section = block.text
            continue
        size = sum(approx_tokens(b.text) for b in current)
        if current and size + approx_tokens(block.text) > TARGET_MAX:
            emit()
            tail_words = " ".join(b.text for b in current).split()[-round(OVERLAP * 3 / 4) :]
            current = [_Block(" ".join(tail_words), current[-1].page)] if tail_words else []
        # Split single oversized blocks by words.
        words = block.text.split()
        step = round(TARGET_MAX * 3 / 4)
        if len(words) > step:
            for i in range(0, len(words), step - round(OVERLAP * 3 / 4)):
                piece = " ".join(words[i : i + step])
                current.append(_Block(piece, block.page))
                emit()
                current = []
        else:
            current.append(block)
    emit()
    return chunks
