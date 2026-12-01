"""Owner-scoped data access (§3 "How user data isolation is enforced", layer 1).

Every function that reads user data takes ``user_id`` as a required argument and
puts it in the WHERE clause. There is deliberately no "get by id" without an
owner check: a resource owned by someone else looks exactly like a missing one.
"""

from __future__ import annotations

import base64
import json
import uuid
from datetime import date, datetime
from typing import Any, TypeVar

from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import ApiError, not_found

from .models import (
    Bill,
    CalculationRow,
    Conversation,
    Document,
    ExtractedField,
    ExtractionRun,
    Premises,
    Profile,
)

T = TypeVar("T", Bill, Document, Premises, Conversation)


async def get_owned(
    session: AsyncSession,
    model: type[T],
    entity_id: uuid.UUID | str,
    user_id: uuid.UUID,
    entity: str | None = None,
) -> T:
    """Return the row if it exists AND belongs to ``user_id``; otherwise 404."""
    try:
        key = entity_id if isinstance(entity_id, uuid.UUID) else uuid.UUID(str(entity_id))
    except ValueError as exc:
        raise not_found(entity or model.__name__) from exc
    row = await session.scalar(select(model).where(model.id == key, model.user_id == user_id))
    if row is None:
        raise not_found(entity or model.__name__)
    return row


# ------------------------------------------------------------------ pagination


def encode_cursor(created: datetime | date, row_id: Any) -> str:
    raw = json.dumps([created.isoformat(), str(row_id)]).encode()
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def decode_cursor(cursor: str) -> tuple[str, str]:
    try:
        raw = base64.urlsafe_b64decode(cursor + "=" * (-len(cursor) % 4))
        created, row_id = json.loads(raw)
        return str(created), str(row_id)
    except (ValueError, TypeError) as exc:
        raise ApiError(422, "INVALID_CURSOR", "The page cursor is invalid.") from exc


# ------------------------------------------------------------------ profiles / premises


async def get_profile(session: AsyncSession, user_id: uuid.UUID) -> Profile:
    profile = await session.get(Profile, user_id)
    if profile is None:
        # Supabase creates this by trigger; guard against a missed trigger.
        profile = Profile(id=user_id, preferred_language="en")
        session.add(profile)
        await session.flush()
    return profile


async def list_premises(session: AsyncSession, user_id: uuid.UUID) -> list[Premises]:
    rows = await session.scalars(
        select(Premises).where(Premises.user_id == user_id).order_by(Premises.created_at)
    )
    return list(rows.all())


async def ensure_premises(
    session: AsyncSession, user_id: uuid.UUID, premises_id: uuid.UUID | None
) -> Premises:
    """Return the given (owned) premises, or the user's first one, creating "Home" if none."""
    if premises_id is not None:
        return await get_owned(session, Premises, premises_id, user_id, "Home")
    existing = await list_premises(session, user_id)
    if existing:
        return existing[0]
    premises = Premises(user_id=user_id, nickname="Home", utility="CEB", tariff_category="DOMESTIC")
    session.add(premises)
    await session.flush()
    return premises


# ------------------------------------------------------------------ bills


async def overlapping_bill(
    session: AsyncSession,
    premises_id: uuid.UUID,
    start: date,
    end: date,
    exclude_id: uuid.UUID | None = None,
) -> Bill | None:
    query = select(Bill).where(
        Bill.premises_id == premises_id,
        text(
            "daterange(bills.period_start, bills.period_end, '[)') && daterange(:s, :e, '[)')"
        ).bindparams(s=start, e=end),
    )
    if exclude_id is not None:
        query = query.where(Bill.id != exclude_id)
    return await session.scalar(query.limit(1))


async def latest_calculation(
    session: AsyncSession, bill_id: uuid.UUID, user_id: uuid.UUID
) -> CalculationRow | None:
    return await session.scalar(
        select(CalculationRow)
        .where(CalculationRow.bill_id == bill_id, CalculationRow.user_id == user_id)
        .order_by(CalculationRow.created_at.desc())
        .limit(1)
    )


async def list_bills(
    session: AsyncSession,
    user_id: uuid.UUID,
    *,
    premises_id: uuid.UUID | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
    limit: int = 20,
    cursor: str | None = None,
    newest_first: bool = True,
) -> list[Bill]:
    query = select(Bill).where(Bill.user_id == user_id)
    if premises_id is not None:
        query = query.where(Bill.premises_id == premises_id)
    if date_from is not None:
        query = query.where(Bill.period_end > date_from)
    if date_to is not None:
        query = query.where(Bill.period_start < date_to)
    if cursor:
        end_iso, row_id = decode_cursor(cursor)
        end = date.fromisoformat(end_iso)
        query = query.where(
            or_(Bill.period_end < end, and_(Bill.period_end == end, Bill.id < uuid.UUID(row_id)))
        )
    order = (
        (Bill.period_end.desc(), Bill.id.desc())
        if newest_first
        else (Bill.period_end.asc(), Bill.id.asc())
    )
    rows = await session.scalars(query.order_by(*order).limit(limit))
    return list(rows.all())


async def latest_calculations_for(
    session: AsyncSession, user_id: uuid.UUID, bill_ids: list[uuid.UUID]
) -> dict[uuid.UUID, CalculationRow]:
    if not bill_ids:
        return {}
    ranked = (
        select(
            CalculationRow,
            func.row_number()
            .over(partition_by=CalculationRow.bill_id, order_by=CalculationRow.created_at.desc())
            .label("rn"),
        )
        .where(CalculationRow.user_id == user_id, CalculationRow.bill_id.in_(bill_ids))
        .subquery()
    )
    from sqlalchemy.orm import aliased

    calc = aliased(CalculationRow, ranked)
    rows = await session.scalars(select(calc).where(ranked.c.rn == 1))
    return {row.bill_id: row for row in rows.all() if row.bill_id is not None}


# ------------------------------------------------------------------ documents


async def latest_run(session: AsyncSession, document_id: uuid.UUID) -> ExtractionRun | None:
    return await session.scalar(
        select(ExtractionRun)
        .where(ExtractionRun.document_id == document_id)
        .order_by(ExtractionRun.started_at.desc())
        .limit(1)
    )


async def run_fields(session: AsyncSession, run_id: uuid.UUID) -> list[ExtractedField]:
    rows = await session.scalars(select(ExtractedField).where(ExtractedField.run_id == run_id))
    return list(rows.all())


async def bill_for_document(
    session: AsyncSession, document_id: uuid.UUID, user_id: uuid.UUID
) -> Bill | None:
    return await session.scalar(
        select(Bill).where(Bill.document_id == document_id, Bill.user_id == user_id)
    )
