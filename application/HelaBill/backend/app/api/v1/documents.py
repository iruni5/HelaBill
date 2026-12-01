"""Upload, processing status, review and confirm routes (§4, §5)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile
from sqlalchemy import and_, or_, select

from app.api.schemas import ConfirmDocument, ExtractionPatch
from app.core.config import get_settings
from app.core.errors import ApiError
from app.core.ratelimit import rate_limit
from app.core.security import CurrentUserDep, SettingsDep
from app.db import repositories as repo
from app.db.models import AuditLog, Bill, Document, ExtractedField, Premises
from app.db.session import SessionDep
from app.documents.gate import check_upload
from app.extraction.extractor import FIELD_NAMES
from app.extraction.normalise import normalise_category, parse_date, parse_number
from app.integrations.storage import StorageError, get_storage
from app.jobs.runner import enqueue
from app.services import bills as bill_service
from app.services.extraction import current_value, extraction_view
from app.services.tariffs import get_tariff_service

router = APIRouter(prefix="/documents", tags=["documents"])

_upload_limit = rate_limit("upload", lambda: get_settings().rate_upload_per_hour, 3600)


def _doc_out(doc: Document, bill_id: uuid.UUID | None = None) -> dict[str, Any]:
    return {
        "id": str(doc.id),
        "filename": doc.original_filename,
        "mime_type": doc.mime_type,
        "status": doc.status,
        "stage": doc.stage,
        "progress_pct": doc.progress_pct,
        "error_code": doc.error_code,
        "created_at": doc.created_at.isoformat() if doc.created_at else None,
        "bill_id": str(bill_id) if bill_id else None,
    }


@router.post("", status_code=202)
async def upload_document(
    request: Request,
    session: SessionDep,
    user: CurrentUserDep,
    settings: SettingsDep,
    file: UploadFile = File(...),
    premises_id: uuid.UUID | None = Form(default=None),
) -> dict[str, Any]:
    await _upload_limit(request)
    data = await file.read(settings.max_upload_bytes + 1)
    gated = check_upload(
        data, max_bytes=settings.max_upload_bytes, max_pages=settings.max_pdf_pages
    )
    existing = await session.scalar(
        select(Document).where(Document.user_id == user.id, Document.sha256 == gated.sha256)
    )
    if existing is not None:
        raise ApiError(
            409,
            "DUPLICATE_UPLOAD",
            "You have already uploaded this file.",
            {"existing_document_id": str(existing.id)},
        )
    if premises_id is not None:
        await repo.get_owned(session, Premises, premises_id, user.id, "Home")
    document_id = uuid.uuid4()
    path = f"{user.id}/{document_id}.{gated.extension}"  # random name, no user text (§9)
    try:
        await get_storage(settings).put(path, gated.data, gated.mime_type)
    except StorageError as exc:
        raise ApiError(
            503, "STORAGE_UNAVAILABLE", "File storage is unavailable. Try again later."
        ) from exc
    filename = (file.filename or f"bill.{gated.extension}")[-120:]
    document = Document(
        id=document_id,
        user_id=user.id,
        premises_id=premises_id,
        storage_path=path,
        original_filename=filename,
        mime_type=gated.mime_type,
        size_bytes=gated.size_bytes,
        sha256=gated.sha256,
        page_count=gated.page_count,
        status="queued",
        stage="queued",
        progress_pct=5,
        delete_after=datetime.now(UTC) + timedelta(days=settings.upload_retention_days),
    )
    session.add(document)
    await session.flush()
    job = await enqueue(session, "extract_document", document_id=document.id)
    session.add(
        AuditLog(
            user_id=user.id,
            action="upload",
            entity="document",
            entity_id=str(document.id),
            meta={"mime": gated.mime_type},
        )
    )
    await session.commit()
    return {"document_id": str(document.id), "job_id": job.id, "status": document.status}


@router.get("")
async def list_documents(
    session: SessionDep,
    user: CurrentUserDep,
    limit: int = Query(default=20, ge=1, le=100),
    cursor: str | None = None,
) -> dict[str, Any]:
    query = select(Document).where(Document.user_id == user.id)
    if cursor:
        created, row_id = repo.decode_cursor(cursor)
        ts = datetime.fromisoformat(created)
        query = query.where(
            or_(
                Document.created_at < ts,
                and_(Document.created_at == ts, Document.id < uuid.UUID(row_id)),
            )
        )
    docs = list(
        (
            await session.scalars(
                query.order_by(Document.created_at.desc(), Document.id.desc()).limit(limit + 1)
            )
        ).all()
    )
    page = docs[:limit]
    bill_rows = (
        (
            await session.execute(
                select(Bill.document_id, Bill.id).where(
                    Bill.user_id == user.id, Bill.document_id.in_([d.id for d in page])
                )
            )
        ).all()
        if page
        else []
    )
    bills = {row[0]: row[1] for row in bill_rows}
    return {
        "items": [
            {
                "id": str(d.id),
                "filename": d.original_filename,
                "status": d.status,
                "created_at": d.created_at.isoformat(),
                "bill_id": str(bills[d.id]) if d.id in bills else None,
            }
            for d in page
        ],
        "next_cursor": repo.encode_cursor(page[-1].created_at, page[-1].id)
        if len(docs) > limit
        else None,
    }


@router.get("/{document_id}")
async def get_document(
    document_id: uuid.UUID, session: SessionDep, user: CurrentUserDep
) -> dict[str, Any]:
    doc = await repo.get_owned(session, Document, document_id, user.id, "Document")
    bill = await repo.bill_for_document(session, doc.id, user.id)
    return _doc_out(doc, bill.id if bill else None)


@router.get("/{document_id}/file-url")
async def document_file_url(
    document_id: uuid.UUID, session: SessionDep, user: CurrentUserDep, settings: SettingsDep
) -> dict[str, Any]:
    doc = await repo.get_owned(session, Document, document_id, user.id, "Document")
    if doc.delete_after < datetime.now(UTC):
        raise ApiError(410, "FILE_EXPIRED", "The original file was deleted after 90 days.")
    try:
        url = await get_storage(settings).signed_url(
            doc.storage_path, settings.signed_url_ttl_seconds
        )
    except StorageError as exc:
        raise ApiError(503, "STORAGE_UNAVAILABLE", "File storage is unavailable.") from exc
    expires = datetime.now(UTC) + timedelta(seconds=settings.signed_url_ttl_seconds)
    return {"url": url, "expires_at": expires.isoformat()}


async def _ready_run(session: SessionDep, doc: Document) -> tuple[Any, list[ExtractedField]]:
    run = await repo.latest_run(session, doc.id)
    if run is None:
        if doc.status == "failed":
            raise ApiError(
                409,
                "NOT_READY",
                "Processing failed for this document.",
                {"error_code": doc.error_code},
            )
        raise ApiError(409, "NOT_READY", "This document is still being processed.")
    return run, await repo.run_fields(session, run.id)


@router.get("/{document_id}/extraction")
async def get_extraction(
    document_id: uuid.UUID, session: SessionDep, user: CurrentUserDep
) -> dict[str, Any]:
    doc = await repo.get_owned(session, Document, document_id, user.id, "Document")
    run, fields = await _ready_run(session, doc)
    return extraction_view(doc.id, run, fields)


def _validate_correction(name: str, value: str) -> str:
    """Normalise a user correction; reject values the engine could not use."""
    text = value.strip()
    if name in ("period_start", "period_end", "due_date"):
        parsed = parse_date(text)
        if parsed is None:
            try:
                parsed = date.fromisoformat(text)
            except ValueError as exc:
                raise _field_error(name, "Enter a date like 2026-11-11.") from exc
        return parsed.isoformat()
    if name == "tariff_category":
        category = normalise_category(text)
        if category is None:
            raise _field_error(name, "Only the domestic tariff is supported.")
        return category
    if name == "account_number":
        digits = "".join(ch for ch in text if ch.isdigit())
        if len(digits) < 4:
            raise _field_error(name, "Enter at least the last 4 digits.")
        return f"****{digits[-4:]}"
    number = parse_number(text, allow_repair=False)
    if number is None:
        raise _field_error(name, "Enter a number.")
    amount, _ = number
    if name in ("prev_reading", "curr_reading", "billing_days"):
        if amount != amount.to_integral_value() or amount < 0:
            raise _field_error(name, "Enter a whole number.")
        return str(int(amount))
    if name == "units_kwh":
        if amount < 0 or amount != amount.quantize(Decimal("0.01")):
            raise _field_error(name, "Enter units with at most 2 decimals.")
        return str(amount)
    return str(amount.quantize(Decimal("0.01")))


def _field_error(name: str, message: str) -> ApiError:
    return ApiError(422, "INVALID_FIELD", message, {"field": name})


@router.patch("/{document_id}/extraction")
async def patch_extraction(
    document_id: uuid.UUID, body: ExtractionPatch, session: SessionDep, user: CurrentUserDep
) -> dict[str, Any]:
    doc = await repo.get_owned(session, Document, document_id, user.id, "Document")
    if doc.status == "confirmed":
        raise ApiError(
            409, "ALREADY_CONFIRMED", "This bill is already confirmed. Edit the bill instead."
        )
    run, fields = await _ready_run(session, doc)
    by_name = {f.field_name: f for f in fields}
    for name, value in body.fields.items():
        if name not in FIELD_NAMES:
            raise _field_error(name, "Unknown field.")
        field = by_name.get(name)
        if field is None:
            field = ExtractedField(run_id=run.id, field_name=name, status="missing")
            session.add(field)
            by_name[name] = field
        if value is None or not value.strip():
            field.user_value = None
            field.status = "missing"
            field.value = None
        else:
            field.user_value = _validate_correction(name, value)
            field.status = "corrected"
    await session.commit()
    fields = await repo.run_fields(session, run.id)
    return extraction_view(doc.id, run, fields)


@router.post("/{document_id}/confirm", status_code=201)
async def confirm_document(
    document_id: uuid.UUID,
    body: ConfirmDocument,
    session: SessionDep,
    user: CurrentUserDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    tariffs = get_tariff_service(settings)
    doc = await repo.get_owned(session, Document, document_id, user.id, "Document")
    if await repo.bill_for_document(session, doc.id, user.id):
        raise ApiError(409, "ALREADY_CONFIRMED", "This document has already been confirmed.")
    run, fields = await _ready_run(session, doc)
    view = extraction_view(doc.id, run, fields)
    if not view["can_confirm"]:
        raise ApiError(
            422,
            "UNRESOLVED_FIELDS",
            "Review the highlighted fields first.",
            {"fields": view["unresolved"]},
        )
    values = {f.field_name: current_value(f) for f in fields}
    account_hash = next(
        (
            f.raw_text.split(":", 1)[1]
            for f in fields
            if f.field_name == "account_number"
            and f.status != "corrected"
            and f.raw_text
            and f.raw_text.startswith("hmac-sha256:")
        ),
        None,
    )
    premises = await _premises_for(
        session, user.id, body.premises_id or doc.premises_id, account_hash
    )

    def dec(name: str) -> Decimal | None:
        raw = values.get(name)
        try:
            return Decimal(raw) if raw else None
        except InvalidOperation:
            return None

    def integer(name: str) -> int | None:
        value = dec(name)
        return int(value) if value is not None else None

    breakdown = {
        k: str(values[k])
        for k in ("energy_charge", "fixed_charge", "sscl", "arrears")
        if values.get(k)
    }
    data = bill_service.BillInput(
        period_start=date.fromisoformat(str(values["period_start"])),
        period_end=date.fromisoformat(str(values["period_end"])),
        units_kwh=dec("units_kwh"),
        prev_reading=integer("prev_reading"),
        curr_reading=integer("curr_reading"),
        meter_digits=len(str(integer("prev_reading")))
        if (
            integer("prev_reading") is not None
            and integer("curr_reading") is not None
            and (integer("curr_reading") or 0) < (integer("prev_reading") or 0)
        )
        else None,
        printed_total=dec("total_payable"),
        due_date=date.fromisoformat(str(values["due_date"])) if values.get("due_date") else None,
        tariff_category=values.get("tariff_category") or premises.tariff_category,
        printed_breakdown=breakdown,
    )
    bill, calc, _ = await bill_service.create_bill(
        session, tariffs, user.id, premises, data, source="upload", document_id=doc.id
    )
    doc.status = "confirmed"
    doc.premises_id = premises.id
    await session.commit()
    return {"bill_id": str(bill.id), "calculation": bill_service.calculation_to_api(tariffs, calc)}


async def _premises_for(
    session: SessionDep, user_id: uuid.UUID, premises_id: uuid.UUID | None, account_hash: str | None
) -> Premises:
    if premises_id is not None:
        return await repo.get_owned(session, Premises, premises_id, user_id, "Home")
    if account_hash:
        match = await session.scalar(
            select(Premises).where(
                Premises.user_id == user_id, Premises.account_ref_hash == account_hash
            )
        )
        if match:
            return match
    premises = await repo.ensure_premises(session, user_id, None)
    if account_hash and premises.account_ref_hash is None:
        premises.account_ref_hash = account_hash
    return premises


@router.delete("/{document_id}", status_code=204)
async def delete_document(
    document_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUserDep,
    settings: SettingsDep,
    with_bill: bool = False,
) -> Response:
    doc = await repo.get_owned(session, Document, document_id, user.id, "Document")
    if with_bill:
        bill = await repo.bill_for_document(session, doc.id, user.id)
        if bill is not None:
            await session.delete(bill)
    try:
        await get_storage(settings).delete(doc.storage_path)
    except StorageError as exc:
        raise ApiError(503, "STORAGE_UNAVAILABLE", "File storage is unavailable.") from exc
    await session.delete(doc)
    session.add(
        AuditLog(user_id=user.id, action="delete", entity="document", entity_id=str(document_id))
    )
    await session.commit()
    return Response(status_code=204)


__all__ = ["Depends", "router"]
