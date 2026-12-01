"""Background jobs in the API process, backed by the Postgres ``jobs`` table (§2 P4).

Jobs are claimed with ``FOR UPDATE SKIP LOCKED``; one job runs at a time; jobs
survive restarts (stale ``running`` jobs are re-queued at start-up); transient
failures retry with exponential back-off, at most 5 attempts.
"""

from __future__ import annotations

import asyncio
import contextlib
import logging
import uuid
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.db.models import Document, Job
from app.db.session import sessionmaker
from app.integrations.storage import StorageError, get_storage
from app.ocr.tesseract import OcrUnavailable
from app.services.extraction import run_pipeline, save_run

log = logging.getLogger("helabill.jobs")
MAX_ATTEMPTS = 5
STALE_AFTER = timedelta(minutes=10)


class PermanentJobError(Exception):
    """Do not retry; mark the job (and its document) failed with this code."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


Handler = Callable[[AsyncSession, Job, Settings], Awaitable[None]]


async def enqueue(
    session: AsyncSession,
    kind: str,
    *,
    document_id: uuid.UUID | None = None,
    payload: dict[str, Any] | None = None,
) -> Job:
    job = Job(kind=kind, document_id=document_id, payload=payload or {}, status="queued")
    session.add(job)
    await session.flush()
    return job


async def _set_stage(
    session: AsyncSession, document: Document, stage: str, pct: int, status: str | None = None
) -> None:
    document.stage = stage
    document.progress_pct = pct
    if status:
        document.status = status
    await session.commit()


async def handle_extract_document(session: AsyncSession, job: Job, settings: Settings) -> None:
    document = await session.get(Document, job.document_id)
    if document is None:
        return  # deleted meanwhile
    await _set_stage(session, document, "reading", 15, "processing")
    data = await get_storage(settings).get(document.storage_path)
    await _set_stage(session, document, "extracting", 45)
    try:
        outcome = await asyncio.to_thread(run_pipeline, data, document.mime_type, settings)
    except OcrUnavailable as exc:
        raise PermanentJobError("OCR_UNAVAILABLE") from exc
    except TimeoutError as exc:
        raise PermanentJobError("OCR_TIMEOUT") from exc
    await _set_stage(session, document, "checking", 85)
    await save_run(session, document.id, outcome)
    document.status = "needs_review"
    document.stage = "done"
    document.progress_pct = 100
    document.error_code = None
    await session.commit()


async def handle_purge_expired(session: AsyncSession, job: Job, settings: Settings) -> None:
    """Delete original files past ``delete_after`` (§9 retention). Bills are kept."""
    storage = get_storage(settings)
    expired = (
        await session.scalars(
            select(Document).where(Document.delete_after < datetime.now(UTC)).limit(200)
        )
    ).all()
    for document in expired:
        try:
            await storage.delete(document.storage_path)
        except StorageError:
            log.warning("could not delete an expired file; will retry next run")
            continue
        await session.delete(document)
    await session.commit()


async def handle_ingest_kb(session: AsyncSession, job: Job, settings: Settings) -> None:
    from app.rag.ingest import ingest_document

    await ingest_document(session, uuid.UUID(job.payload["kb_document_id"]), settings)


HANDLERS: dict[str, Handler] = {
    "extract_document": handle_extract_document,
    "purge_expired": handle_purge_expired,
    "ingest_kb_document": handle_ingest_kb,
}

CLAIM_SQL = text("""
    update jobs set status = 'running', locked_at = now(), attempts = attempts + 1
    where id = (
      select id from jobs
      where status = 'queued' and run_after <= now()
      order by id
      for update skip locked
      limit 1
    )
    returning id
""")


async def requeue_stale(settings: Settings) -> None:
    async with sessionmaker()() as session:
        await session.execute(
            text(
                "update jobs set status = 'queued', locked_at = null "
                "where status = 'running' and locked_at < now() - make_interval(mins => 10)"
            )
        )
        await session.commit()


async def run_one(settings: Settings) -> bool:
    """Claim and run a single job. Returns False if the queue was empty."""
    async with sessionmaker()() as session:
        job_id = await session.scalar(CLAIM_SQL)
        await session.commit()
        if job_id is None:
            return False
        job = await session.get(Job, job_id)
        assert job is not None
        kind = job.kind
        try:
            await HANDLERS[kind](session, job, settings)
            finished = await session.get(Job, job_id)
            assert finished is not None
            finished.status = "done"
            finished.last_error = None
            await session.commit()
        except PermanentJobError as exc:
            await session.rollback()
            await _fail(session, job_id, exc.code, retry=False)
        except Exception as exc:  # transient or unknown: retry with back-off
            log.warning("job %s (%s) failed: %s", job_id, kind, type(exc).__name__)
            await session.rollback()
            code = "STORAGE_UNAVAILABLE" if isinstance(exc, StorageError) else "PROCESSING_FAILED"
            await _fail(session, job_id, code, retry=True)
        return True


async def _fail(session: AsyncSession, job_id: int, code: str, *, retry: bool) -> None:
    job = await session.get(Job, job_id)
    if job is None:
        return
    job.last_error = code
    if retry and job.attempts < MAX_ATTEMPTS:
        job.status = "queued"
        job.run_after = datetime.now(UTC) + timedelta(seconds=10 * 2**job.attempts)
        job.locked_at = None
    else:
        job.status = "failed"
        if job.document_id is not None:
            document = await session.get(Document, job.document_id)
            if document is not None:
                document.status = "failed"
                document.stage = "failed"
                document.error_code = code
    await session.commit()


async def run_until_empty(settings: Settings, limit: int = 50) -> int:
    """Run queued jobs now (used by tests and the seed script)."""
    count = 0
    while count < limit and await run_one(settings):
        count += 1
    return count


class JobRunner:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._task: asyncio.Task[None] | None = None
        self._stop = asyncio.Event()
        self._last_purge = datetime.min.replace(tzinfo=UTC)

    def start(self) -> None:
        self._task = asyncio.create_task(self._loop(), name="helabill-job-runner")

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            await asyncio.wait([self._task], timeout=10)

    async def _maybe_schedule_purge(self) -> None:
        now = datetime.now(UTC)
        if now - self._last_purge < timedelta(hours=1):
            return
        self._last_purge = now
        async with sessionmaker()() as session:
            pending = await session.scalar(
                select(Job.id).where(Job.kind == "purge_expired", Job.status == "queued").limit(1)
            )
            if pending is None:
                await enqueue(session, "purge_expired")
                await session.commit()

    async def _loop(self) -> None:
        try:
            await requeue_stale(self.settings)
        except Exception:
            log.warning("job runner could not reach the database at start-up")
        while not self._stop.is_set():
            try:
                await self._maybe_schedule_purge()
                worked = await run_one(self.settings)
            except Exception:
                log.exception("job runner loop error")
                worked = False
            if not worked:
                with contextlib.suppress(TimeoutError):
                    await asyncio.wait_for(
                        self._stop.wait(), timeout=self.settings.jobs_poll_seconds
                    )
