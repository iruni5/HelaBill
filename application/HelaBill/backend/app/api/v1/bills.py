"""Calculator, tariffs, bills and analytics routes (§4)."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query, Request, Response

from app.analytics.summary import consumption_points, summary
from app.api.schemas import BillCreate, BillUpdate, CalculatorRequest
from app.core.config import get_settings
from app.core.errors import ApiError, not_found
from app.core.ratelimit import rate_limit
from app.core.security import CurrentUserDep, SettingsDep
from app.db import repositories as repo
from app.db.models import AuditLog, Bill, Document
from app.db.session import SessionDep
from app.services import bills as bill_service
from app.services.bills import BillInput
from app.services.tariffs import get_tariff_service

router = APIRouter()

_calc_limit = rate_limit("calculator", lambda: get_settings().rate_calculator_per_minute, 60)


# ---------------------------------------------------------------- calculator (public)


@router.post("/calculator", tags=["calculator"], dependencies=[Depends(_calc_limit)])
async def calculator(body: CalculatorRequest, settings: SettingsDep) -> dict[str, Any]:
    tariffs = get_tariff_service(settings)
    units, _ = bill_service.resolve_units(
        BillInput(
            period_start=body.period_start,
            period_end=body.period_end,
            units_kwh=body.units_kwh,
            prev_reading=body.prev_reading,
            curr_reading=body.curr_reading,
            meter_digits=body.meter_digits,
        )
    )
    result = tariffs.calculate(body.category, body.period_start, body.period_end, units)
    return tariffs.serialize_result(result)


# ---------------------------------------------------------------- tariffs (public)


@router.get("/tariffs", tags=["tariffs"])
async def list_tariffs(settings: SettingsDep, category: str | None = None) -> dict[str, Any]:
    tariffs = get_tariff_service(settings)
    versions = tariffs.state.book.versions(category)
    return {
        "items": [tariffs.version_summary(v) for v in versions],
        "allow_draft": tariffs.allow_draft,
    }


@router.get("/tariffs/{version_id}", tags=["tariffs"])
async def get_tariff(version_id: str, settings: SettingsDep) -> dict[str, Any]:
    tariffs = get_tariff_service(settings)
    version = tariffs.state.book.get(version_id)
    if version is None:
        raise not_found("Tariff version")
    return tariffs.version_detail(version)


# ---------------------------------------------------------------- bills


def _to_input(body: BillCreate) -> BillInput:
    return BillInput(
        period_start=body.period_start,
        period_end=body.period_end,
        units_kwh=body.units_kwh,
        prev_reading=body.prev_reading,
        curr_reading=body.curr_reading,
        meter_digits=body.meter_digits,
        printed_total=body.printed_total,
        due_date=body.due_date,
        tariff_category=body.tariff_category,
    )


@router.post("/bills", status_code=201, tags=["bills"])
async def create_bill(
    body: BillCreate, session: SessionDep, user: CurrentUserDep, settings: SettingsDep
) -> dict[str, Any]:
    tariffs = get_tariff_service(settings)
    premises = await repo.ensure_premises(session, user.id, body.premises_id)
    bill, calc, _ = await bill_service.create_bill(
        session, tariffs, user.id, premises, _to_input(body), source="manual"
    )
    await session.commit()
    return {
        "bill": bill_service.bill_to_api(bill),
        "calculation": bill_service.calculation_to_api(tariffs, calc),
    }


@router.get("/bills", tags=["bills"])
async def list_bills(
    session: SessionDep,
    user: CurrentUserDep,
    premises_id: uuid.UUID | None = None,
    date_from: date | None = Query(default=None, alias="from"),
    date_to: date | None = Query(default=None, alias="to"),
    limit: int = Query(default=20, ge=1, le=100),
    cursor: str | None = None,
) -> dict[str, Any]:
    bills = await repo.list_bills(
        session,
        user.id,
        premises_id=premises_id,
        date_from=date_from,
        date_to=date_to,
        limit=limit + 1,
        cursor=cursor,
    )
    page = bills[:limit]
    calcs = await repo.latest_calculations_for(session, user.id, [b.id for b in page])
    next_cursor = (
        repo.encode_cursor(page[-1].period_end, page[-1].id) if len(bills) > limit else None
    )
    return {
        "items": [bill_service.bill_summary(b, calcs.get(b.id)) for b in page],
        "next_cursor": next_cursor,
    }


@router.get("/bills/compare", tags=["bills"])
async def compare_bills(
    session: SessionDep, user: CurrentUserDep, a: uuid.UUID, b: uuid.UUID
) -> dict[str, Any]:
    if a == b:
        raise ApiError(422, "SAME_BILL", "Choose two different bills to compare.")
    bill_a = await repo.get_owned(session, Bill, a, user.id, "Bill")
    bill_b = await repo.get_owned(session, Bill, b, user.id, "Bill")
    # Order chronologically so deltas read "later minus earlier".
    if bill_b.period_start < bill_a.period_start:
        bill_a, bill_b = bill_b, bill_a
    calcs = await repo.latest_calculations_for(session, user.id, [bill_a.id, bill_b.id])
    sa = bill_service.bill_summary(bill_a, calcs.get(bill_a.id))
    sb = bill_service.bill_summary(bill_b, calcs.get(bill_b.id))
    comparison = bill_service.compare_summaries(sa, sb)
    keys = comparison.pop("explanation_keys")
    return {
        "a": sa,
        "b": sb,
        "deltas": comparison,
        "explanation_keys": keys,
        "different_premises": bill_a.premises_id != bill_b.premises_id,
    }


@router.get("/bills/{bill_id}", tags=["bills"])
async def get_bill(
    bill_id: uuid.UUID, session: SessionDep, user: CurrentUserDep, settings: SettingsDep
) -> dict[str, Any]:
    tariffs = get_tariff_service(settings)
    bill = await repo.get_owned(session, Bill, bill_id, user.id, "Bill")
    calc = await repo.latest_calculation(session, bill.id, user.id)
    document = None
    if bill.document_id is not None:
        doc = await session.get(Document, bill.document_id)
        if doc is not None and doc.user_id == user.id:
            document = {"id": str(doc.id), "filename": doc.original_filename}
    return {
        "bill": bill_service.bill_to_api(bill),
        "calculation": bill_service.calculation_to_api(tariffs, calc) if calc else None,
        "summary": bill_service.bill_summary(bill, calc),
        "document": document,
    }


@router.patch("/bills/{bill_id}", tags=["bills"])
async def patch_bill(
    bill_id: uuid.UUID,
    body: BillUpdate,
    session: SessionDep,
    user: CurrentUserDep,
    settings: SettingsDep,
) -> dict[str, Any]:
    tariffs = get_tariff_service(settings)
    bill = await repo.get_owned(session, Bill, bill_id, user.id, "Bill")
    changes = body.model_dump(exclude_unset=True)
    bill, calc, _ = await bill_service.update_bill(session, tariffs, bill, changes)
    session.add(AuditLog(user_id=user.id, action="update", entity="bill", entity_id=str(bill.id)))
    await session.commit()
    return {
        "bill": bill_service.bill_to_api(bill),
        "calculation": bill_service.calculation_to_api(tariffs, calc),
    }


@router.delete("/bills/{bill_id}", status_code=204, tags=["bills"])
async def delete_bill(bill_id: uuid.UUID, session: SessionDep, user: CurrentUserDep) -> Response:
    bill = await repo.get_owned(session, Bill, bill_id, user.id, "Bill")
    await session.delete(bill)
    session.add(AuditLog(user_id=user.id, action="delete", entity="bill", entity_id=str(bill_id)))
    await session.commit()
    return Response(status_code=204)


# ---------------------------------------------------------------- analytics


@router.get("/analytics/summary", tags=["analytics"])
async def analytics_summary(
    session: SessionDep, user: CurrentUserDep, premises_id: uuid.UUID | None = None
) -> dict[str, Any]:
    return await summary(session, user.id, premises_id)


@router.get("/analytics/consumption", tags=["analytics"])
async def analytics_consumption(
    request: Request,
    session: SessionDep,
    user: CurrentUserDep,
    premises_id: uuid.UUID | None = None,
    date_from: date | None = Query(default=None, alias="from"),
    date_to: date | None = Query(default=None, alias="to"),
) -> dict[str, Any]:
    points = await consumption_points(session, user.id, premises_id, date_from, date_to)
    return {"points": points}
