"""Register and ingest knowledge sources from data/kb_manifest.yaml.

PowerShell, from application\\HelaBill\\backend:
    uv run python -m app.rag.cli --explainers
    uv run python -m app.rag.cli --file C:\\Downloads\\Annex-2.pdf --id pucsl-tariff-table-2026-05

Only sources listed in the manifest can be ingested (curated sources only, §7).
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import uuid
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import yaml
from sqlalchemy import select

from app.core.config import APP_ROOT, get_settings
from app.db.models import KbDocument
from app.db.session import init_engine, sessionmaker
from app.integrations.storage import get_storage

from .ingest import ingest_document

MANIFEST = APP_ROOT / "data" / "kb_manifest.yaml"


def _date(value: Any) -> date | None:
    if value is None or isinstance(value, date):
        return value
    return date.fromisoformat(str(value))


async def register_and_ingest(entry: dict[str, Any], path: Path) -> str:
    settings = get_settings()
    data = await asyncio.to_thread(path.read_bytes)
    digest = hashlib.sha256(data).hexdigest()
    async with sessionmaker()() as session:
        existing = await session.scalar(select(KbDocument).where(KbDocument.sha256 == digest))
        if existing is not None:
            return f"{entry['id']}: already ingested ({existing.status})"
        doc_id = uuid.uuid4()
        ext = path.suffix.lower().lstrip(".") or "txt"
        storage_path = f"kb/{doc_id}.{ext}"
        await get_storage(settings).put(storage_path, data, "application/octet-stream")
        session.add(
            KbDocument(
                id=doc_id,
                source_url=entry["url"],
                title=entry["title"],
                publisher=entry["publisher"],
                doc_type=entry["doc_type"],
                language=entry.get("language", "en"),
                published_on=_date(entry.get("published_on")),
                effective_from=_date(entry.get("effective_from")),
                effective_to=_date(entry.get("effective_to")),
                sha256=digest,
                storage_path=storage_path,
                status="pending",
                retrieved_at=datetime.now(UTC),
            )
        )
        await session.commit()
        chunks = await ingest_document(session, doc_id, settings)
    return f"{entry['id']}: {chunks} chunks"


async def main_async(args: argparse.Namespace) -> None:
    init_engine(get_settings())
    entries = {e["id"]: e for e in yaml.safe_load(MANIFEST.read_text(encoding="utf-8"))["sources"]}
    jobs: list[tuple[dict[str, Any], Path]] = []
    if args.explainers:
        jobs += [
            (e, MANIFEST.parent / e["local_path"]) for e in entries.values() if e.get("local_path")
        ]
    if args.file:
        if args.id not in entries:
            raise SystemExit(f"--id must be one of: {', '.join(entries)}")
        jobs.append((entries[args.id], Path(args.file)))
    for entry, path in jobs:
        print(await register_and_ingest(entry, path))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--explainers", action="store_true", help="ingest HelaBill explainers")
    parser.add_argument("--file", help="local copy of an official source listed in the manifest")
    parser.add_argument("--id", help="manifest entry id for --file")
    asyncio.run(main_async(parser.parse_args()))


if __name__ == "__main__":
    main()
