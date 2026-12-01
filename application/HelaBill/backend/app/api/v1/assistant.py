"""Assistant, knowledge centre and admin routes (§4)."""

from __future__ import annotations

import hashlib
import uuid
from datetime import UTC, date, datetime
from typing import Any

import yaml
from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.exc import IntegrityError
from tariff_engine import RulesInvalid, parse_version

from app.api.schemas import ConversationCreate, Language, MessageCreate, VerifyTariff
from app.assistant.llm import LLMUnavailable, get_llm
from app.assistant.service import answer_stream, check_and_count_quota, usage_today
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.ratelimit import rate_limit
from app.core.security import AdminUserDep, CurrentUserDep, SettingsDep
from app.db import repositories as repo
from app.db.models import AuditLog, Conversation, KbDocument, Message, TariffVersionRow
from app.db.session import SessionDep
from app.integrations.storage import StorageError, get_storage
from app.jobs.runner import enqueue
from app.rag.retriever import get_embedder, retrieve
from app.services.tariffs import _jsonable, get_tariff_service

router = APIRouter()


def _conv_out(c: Conversation) -> dict[str, Any]:
    return {
        "id": str(c.id),
        "title": c.title,
        "language": c.language,
        "created_at": c.created_at.isoformat(),
        "updated_at": c.updated_at.isoformat(),
    }


# ---------------------------------------------------------------- assistant


@router.post("/assistant/conversations", status_code=201, tags=["assistant"])
async def create_conversation(
    body: ConversationCreate, session: SessionDep, user: CurrentUserDep
) -> dict[str, Any]:
    conv = Conversation(user_id=user.id, language=body.language)
    session.add(conv)
    await session.flush()
    await session.refresh(conv)
    await session.commit()
    return _conv_out(conv)


@router.get("/assistant/conversations", tags=["assistant"])
async def list_conversations(
    session: SessionDep,
    user: CurrentUserDep,
    limit: int = Query(default=20, ge=1, le=100),
    cursor: str | None = None,
) -> dict[str, Any]:
    query = select(Conversation).where(Conversation.user_id == user.id)
    if cursor:
        updated, row_id = repo.decode_cursor(cursor)
        ts = datetime.fromisoformat(updated)
        query = query.where(
            or_(
                Conversation.updated_at < ts,
                and_(Conversation.updated_at == ts, Conversation.id < uuid.UUID(row_id)),
            )
        )
    rows = list(
        (
            await session.scalars(
                query.order_by(Conversation.updated_at.desc(), Conversation.id.desc()).limit(
                    limit + 1
                )
            )
        ).all()
    )
    page = rows[:limit]
    return {
        "items": [_conv_out(c) for c in page],
        "next_cursor": repo.encode_cursor(page[-1].updated_at, page[-1].id)
        if len(rows) > limit
        else None,
    }


@router.get("/assistant/usage", tags=["assistant"])
async def assistant_usage(
    session: SessionDep, user: CurrentUserDep, settings: SettingsDep
) -> dict[str, Any]:
    return {
        "requests_today": await usage_today(session, user.id),
        "daily_limit": settings.ai_daily_limit_per_user,
        "available": settings.ai_configured,
    }


@router.get("/assistant/conversations/{conversation_id}", tags=["assistant"])
async def get_conversation(
    conversation_id: uuid.UUID, session: SessionDep, user: CurrentUserDep
) -> dict[str, Any]:
    conv = await repo.get_owned(session, Conversation, conversation_id, user.id, "Conversation")
    messages = (
        await session.scalars(
            select(Message)
            .where(Message.conversation_id == conv.id, Message.role.in_(["user", "assistant"]))
            .order_by(Message.id)
        )
    ).all()
    return {
        **_conv_out(conv),
        "messages": [
            {
                "id": m.id,
                "role": m.role,
                "content": m.content,
                "citations": m.citations,
                "created_at": m.created_at.isoformat(),
            }
            for m in messages
        ],
    }


@router.delete("/assistant/conversations/{conversation_id}", status_code=204, tags=["assistant"])
async def delete_conversation(
    conversation_id: uuid.UUID, session: SessionDep, user: CurrentUserDep
) -> Response:
    conv = await repo.get_owned(session, Conversation, conversation_id, user.id, "Conversation")
    await session.delete(conv)
    await session.commit()
    return Response(status_code=204)


@router.post("/assistant/conversations/{conversation_id}/messages", tags=["assistant"])
async def post_message(
    conversation_id: uuid.UUID,
    body: MessageCreate,
    session: SessionDep,
    user: CurrentUserDep,
    settings: SettingsDep,
) -> StreamingResponse:
    conv = await repo.get_owned(session, Conversation, conversation_id, user.id, "Conversation")
    bill_id = body.context.bill_id if body.context else None
    if bill_id is not None:
        from app.db.models import Bill

        await repo.get_owned(session, Bill, bill_id, user.id, "Bill")
    try:
        llm = get_llm(settings)
    except LLMUnavailable as exc:
        raise ApiError(
            503,
            "AI_UNAVAILABLE",
            "The assistant is not available right now. Everything else still works.",
        ) from exc
    requests_today = await check_and_count_quota(session, user.id, settings)
    stream = answer_stream(llm, settings, user.id, conv.id, body.content, bill_id, requests_today)
    return StreamingResponse(
        stream,
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# ---------------------------------------------------------------- knowledge (public)


_search_limit = rate_limit("kb_search", lambda: get_settings().rate_search_per_minute, 60)


@router.get("/knowledge/documents", tags=["knowledge"])
async def knowledge_documents(
    session: SessionDep, language: Language | None = None, q: str | None = None
) -> dict[str, Any]:
    query = select(KbDocument).where(KbDocument.status.in_(["ingested", "pending"]))
    if language:
        query = query.where(KbDocument.language == language)
    if q:
        like = f"%{q.strip()[:80]}%"
        query = query.where(or_(KbDocument.title.ilike(like), KbDocument.publisher.ilike(like)))
    rows = (
        await session.scalars(
            query.order_by(KbDocument.published_on.desc().nulls_last(), KbDocument.title)
        )
    ).all()
    return {
        "items": [
            {
                "id": str(d.id),
                "title": d.title,
                "publisher": d.publisher,
                "doc_type": d.doc_type,
                "published_on": d.published_on.isoformat() if d.published_on else None,
                "url": d.source_url,
                "language": d.language,
                "status": d.status,
            }
            for d in rows
        ]
    }


@router.get("/knowledge/search", tags=["knowledge"], dependencies=[Depends(_search_limit)])
async def knowledge_search(
    session: SessionDep,
    settings: SettingsDep,
    q: str = Query(min_length=2, max_length=300),
    language: Language | None = None,
) -> dict[str, Any]:
    results, mode = await retrieve(session, q, embedder=get_embedder(settings), language=language)
    return {
        "mode": mode,
        "results": [
            {
                "document": {
                    "id": r.document_id,
                    "title": r.title,
                    "publisher": r.publisher,
                    "url": r.url,
                    "published_on": r.published_on.isoformat() if r.published_on else None,
                },
                "section": r.section,
                "page": r.page,
                "snippet": r.snippet(),
                "score": round(r.score, 5),
            }
            for r in results
        ],
    }


# ---------------------------------------------------------------- admin


@router.post("/admin/knowledge/documents", status_code=202, tags=["admin"])
async def admin_add_knowledge(
    session: SessionDep,
    admin: AdminUserDep,
    settings: SettingsDep,
    file: UploadFile = File(...),
    source_url: str = Form(..., max_length=500),
    title: str = Form(..., max_length=200),
    publisher: str = Form(..., max_length=120),
    doc_type: str = Form(..., max_length=40),
    language: Language = Form("en"),
    published_on: date | None = Form(default=None),
) -> dict[str, Any]:
    data = await file.read(settings.max_upload_bytes * 3 + 1)
    if len(data) > settings.max_upload_bytes * 3:
        raise ApiError(413, "FILE_TOO_LARGE", "Knowledge files must be 30 MB or smaller.")
    name = (file.filename or "").lower()
    if not (data.startswith(b"%PDF-") or name.endswith((".md", ".txt"))):
        raise ApiError(415, "UNSUPPORTED_TYPE", "Upload a PDF, Markdown or text file.")
    ext = "pdf" if data.startswith(b"%PDF-") else name.rsplit(".", 1)[-1]
    digest = hashlib.sha256(data).hexdigest()
    doc_id = uuid.uuid4()
    path = f"kb/{doc_id}.{ext}"
    try:
        await get_storage(settings).put(
            path, data, "application/pdf" if ext == "pdf" else "text/plain"
        )
    except StorageError as exc:
        raise ApiError(503, "STORAGE_UNAVAILABLE", "File storage is unavailable.") from exc
    doc = KbDocument(
        id=doc_id,
        source_url=source_url,
        title=title,
        publisher=publisher,
        doc_type=doc_type,
        language=language,
        published_on=published_on,
        sha256=digest,
        storage_path=path,
        status="pending",
        retrieved_at=datetime.now(UTC),
    )
    session.add(doc)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise ApiError(
            409, "DUPLICATE_DOCUMENT", "This document is already in the knowledge base."
        ) from exc
    job = await enqueue(session, "ingest_kb_document", payload={"kb_document_id": str(doc.id)})
    session.add(
        AuditLog(user_id=admin.id, action="kb_add", entity="kb_document", entity_id=str(doc.id))
    )
    await session.commit()
    return {"job_id": job.id, "document_id": str(doc.id)}


@router.post("/admin/tariffs/import", status_code=201, tags=["admin"])
async def admin_import_tariffs(
    session: SessionDep, admin: AdminUserDep, settings: SettingsDep, file: UploadFile = File(...)
) -> dict[str, Any]:
    raw = await file.read(512_000)
    try:
        documents = [d for d in yaml.safe_load_all(raw.decode("utf-8")) if d]
    except (yaml.YAMLError, UnicodeDecodeError) as exc:
        raise ApiError(422, "RULES_INVALID", "The file is not valid YAML.") from exc
    tariffs = get_tariff_service(settings)
    created: list[str] = []
    for data in documents:
        try:
            version = parse_version(data)
        except RulesInvalid as exc:
            raise ApiError(422, exc.code, exc.message, {"details": str(exc.details)}) from exc
        if await session.get(TariffVersionRow, version.id):
            raise ApiError(409, "VERSION_EXISTS", f"Version {version.id} already exists.")
        await tariffs.insert_draft(session, _jsonable(data), version)
        created.append(version.id)
    session.add(
        AuditLog(
            user_id=admin.id,
            action="tariff_import",
            entity="tariff_version",
            meta={"versions": created},
        )
    )
    await session.commit()
    await tariffs.load_from_db(session)
    return {"versions": created}


@router.post("/admin/tariffs/{version_id}/verify", tags=["admin"])
async def admin_verify_tariff(
    version_id: str,
    body: VerifyTariff,
    session: SessionDep,
    admin: AdminUserDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    row = await session.get(TariffVersionRow, version_id)
    if row is None:
        raise ApiError(404, "NOT_FOUND", "Tariff version not found")
    row.status = "verified"
    row.verified_by = body.verified_by
    row.verified_at = func.now()
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        raise ApiError(409, "OVERLAP", "Another verified version overlaps these dates.") from exc
    session.add(
        AuditLog(
            user_id=admin.id, action="tariff_verify", entity="tariff_version", entity_id=version_id
        )
    )
    await session.commit()
    tariffs = get_tariff_service(settings)
    await tariffs.load_from_db(session)
    version = tariffs.state.book.get(version_id)
    return tariffs.version_detail(version) if version else {"id": version_id, "status": "verified"}


__all__ = ["Request", "router", "text"]
