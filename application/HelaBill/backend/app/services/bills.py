"""Bill use cases: create (manual or confirmed upload), recalculate, compare (§4, §6).

Every money value here comes from the tariff engine; this module only stores and
compares engine results, using Decimal throughout.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from tariff_engine import CalculationResult, InvalidInput, units_from_readings

from app.core.errors import ApiError
from app.db import repositories as repo
from app.db.models import AuditLog, Bill, CalculationRow, Premises

from .tariffs import TariffService

TWO_DP = Decimal("0.01")
ONE_DP = Decimal("0.1")
MAX_DOMESTIC_UNITS = Decimal(3000)  # §5 "Units plausible"


@dataclass
class BillInput:
    period_start: date
    period_end: date
    units_kwh: Decimal | None = None
    prev_reading: int | None = None
    curr_reading: int | None = None
    meter_digits: int | None = None
    printed_total: Decimal | None = None
    due_date: date | None = None
    tariff_category: str = "DOMESTIC"
    printed_breakdown: dict[str, str] = field(default_factory=dict)


def resolve_units(data: BillInput) -> tuple[Decimal, bool]:
    """Units from the input: explicit units, or readings (checked to agree if both given)."""
    rolled = False
    from_readings: Decimal | None = None
    if data.prev_reading is not None or data.curr_reading is not None:
        if data.prev_reading is None or data.curr_reading is None:
            raise ApiError(422, "INVALID_INPUT", "Enter both the previous and current reading.")
        try:
            from_readings, rolled = units_from_readings(
                data.prev_reading, data.curr_reading, meter_digits=data.meter_digits
            )
        except InvalidInput as exc:
            raise ApiError(422, "INVALID_READINGS", exc.message, dict(exc.details)) from exc
    if data.units_kwh is not None:
        if from_readings is not None and from_readings != data.units_kwh:
            raise ApiError(
                422,
                "READINGS_UNITS_MISMATCH",
                "Current minus previous reading does not equal the units.",
                {"from_readings": str(from_readings), "units_kwh": str(data.units_kwh)},
            )
        units = data.units_kwh
    elif from_readings is not None:
        units = from_readings
    else:
        raise ApiError(422, "INVALID_INPUT", "Enter the units (kWh) or both meter readings.")
    units = units.quantize(TWO_DP)  # NUMERIC(10,2): keep API output identical before/after a reload
    if units > MAX_DOMESTIC_UNITS:
        raise ApiError(
            422, "UNITS_IMPLAUSIBLE", "Units above 3,000 kWh are not plausible for a home."
        )
    return units, rolled


async def create_bill(
    session: AsyncSession,
    tariffs: TariffService,
    user_id: uuid.UUID,
    premises: Premises,
    data: BillInput,
    *,
    source: str,
    document_id: uuid.UUID | None = None,
) -> tuple[Bill, CalculationRow, CalculationResult]:
    units, rolled = resolve_units(data)
    result = tariffs.calculate(data.tariff_category, data.period_start, data.period_end, units)
    await _raise_if_overlap(session, premises.id, data.period_start, data.period_end)
    bill = Bill(
        user_id=user_id,
        premises_id=premises.id,
        document_id=document_id,
        source=source,
        period_start=data.period_start,
        period_end=data.period_end,
        prev_reading=data.prev_reading,
        curr_reading=data.curr_reading,
        meter_rollover=rolled,
        meter_digits=data.meter_digits if rolled else None,
        units_kwh=units,
        tariff_category=data.tariff_category.upper(),
        printed_total=_q(data.printed_total),
        printed_breakdown=data.printed_breakdown,
        due_date=data.due_date,
    )
    session.add(bill)
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        if _is_overlap(exc):
            raise _overlap_error(None) from exc
        raise
    calc = await store_calculation(session, user_id, bill.id, result)
    session.add(
        AuditLog(
            user_id=user_id,
            action="create",
            entity="bill",
            entity_id=str(bill.id),
            meta={"source": source},
        )
    )
    return bill, calc, result


async def update_bill(
    session: AsyncSession, tariffs: TariffService, bill: Bill, changes: dict[str, Any]
) -> tuple[Bill, CalculationRow, CalculationResult]:
    data = BillInput(
        period_start=changes.get("period_start", bill.period_start),
        period_end=changes.get("period_end", bill.period_end),
        units_kwh=changes.get(
            "units_kwh",
            None if ("prev_reading" in changes or "curr_reading" in changes) else bill.units_kwh,
        ),
        prev_reading=changes.get("prev_reading", bill.prev_reading),
        curr_reading=changes.get("curr_reading", bill.curr_reading),
        meter_digits=changes.get("meter_digits", bill.meter_digits),
        printed_total=changes.get("printed_total", bill.printed_total),
        due_date=changes.get("due_date", bill.due_date),
        tariff_category=changes.get("tariff_category") or bill.tariff_category,
    )
    if (
        "units_kwh" in changes
        and changes["units_kwh"] is not None
        and not ("prev_reading" in changes or "curr_reading" in changes)
    ):
        data.prev_reading = None
        data.curr_reading = None
    units, rolled = resolve_units(data)
    result = tariffs.calculate(data.tariff_category, data.period_start, data.period_end, units)
    await _raise_if_overlap(
        session, bill.premises_id, data.period_start, data.period_end, exclude_id=bill.id
    )
    bill.period_start, bill.period_end = data.period_start, data.period_end
    bill.prev_reading, bill.curr_reading = data.prev_reading, data.curr_reading
    bill.meter_rollover, bill.meter_digits = rolled, data.meter_digits if rolled else None
    bill.units_kwh, bill.printed_total = units, _q(data.printed_total)
    bill.due_date, bill.tariff_category = data.due_date, data.tariff_category.upper()
    try:
        await session.flush()
    except IntegrityError as exc:
        await session.rollback()
        if _is_overlap(exc):
            raise _overlap_error(None) from exc
        raise
    calc = await store_calculation(session, bill.user_id, bill.id, result)
    return bill, calc, result


async def store_calculation(
    session: AsyncSession,
    user_id: uuid.UUID,
    bill_id: uuid.UUID | None,
    result: CalculationResult,
) -> CalculationRow:
    data = result.to_dict()
    row = CalculationRow(
        user_id=user_id,
        bill_id=bill_id,
        tariff_version_ids=list(result.tariff_version_ids),
        engine_version=result.engine_version,
        input={
            "request": data["input"],
            "segments": data["segments"],
            "policies_used": data["policies_used"],
            "totals": {
                "energy_total": data["energy_total"],
                "fixed_total": data["fixed_total"],
                "levy_total": data["levy_total"],
            },
        },
        line_items=data["line_items"],
        total=result.total,
        is_estimate=result.is_estimate,
        warnings=list(result.warnings),
    )
    session.add(row)
    await session.flush()
    await session.refresh(row)
    return row


def calculation_to_api(tariffs: TariffService, row: CalculationRow) -> dict[str, Any]:
    totals = row.input.get("totals", {})
    versions = [tariffs.state.book.get(v) for v in row.tariff_version_ids]
    return {
        "id": str(row.id),
        "created_at": row.created_at.isoformat() if row.created_at else None,
        "engine_version": row.engine_version,
        "total": str(row.total),
        "energy_total": totals.get("energy_total"),
        "fixed_total": totals.get("fixed_total"),
        "levy_total": totals.get("levy_total"),
        "is_estimate": row.is_estimate,
        "warnings": list(row.warnings),
        "line_items": row.line_items,
        "segments": row.input.get("segments", []),
        "input": row.input.get("request", {}),
        "policies_used": row.input.get("policies_used", {}),
        "tariff_versions": [
            tariffs.version_summary(v) if v is not None else {"id": vid, "status": "unknown"}
            for vid, v in zip(row.tariff_version_ids, versions, strict=True)
        ],
    }


def bill_to_api(bill: Bill) -> dict[str, Any]:
    return {
        "id": str(bill.id),
        "premises_id": str(bill.premises_id),
        "document_id": str(bill.document_id) if bill.document_id else None,
        "source": bill.source,
        "period_start": bill.period_start.isoformat(),
        "period_end": bill.period_end.isoformat(),
        "days": (bill.period_end - bill.period_start).days,
        "prev_reading": bill.prev_reading,
        "curr_reading": bill.curr_reading,
        "meter_rollover": bill.meter_rollover,
        "units_kwh": str(bill.units_kwh),
        "tariff_category": bill.tariff_category,
        "printed_total": _s(bill.printed_total),
        "printed_breakdown": bill.printed_breakdown or {},
        "due_date": bill.due_date.isoformat() if bill.due_date else None,
        "confirmed_at": bill.confirmed_at.isoformat() if bill.confirmed_at else None,
    }


def bill_summary(bill: Bill, calc: CalculationRow | None) -> dict[str, Any]:
    days = (bill.period_end - bill.period_start).days
    units = Decimal(bill.units_kwh)
    calculated = Decimal(calc.total) if calc else None
    difference = (
        (Decimal(bill.printed_total) - calculated).quantize(TWO_DP)
        if bill.printed_total is not None and calculated is not None
        else None
    )
    cost_per_kwh = (
        (calculated / units).quantize(TWO_DP, ROUND_HALF_UP)
        if (calculated is not None and units > 0)
        else None
    )
    segments = calc.input.get("segments", []) if calc else []
    return {
        "id": str(bill.id),
        "premises_id": str(bill.premises_id),
        "period_start": bill.period_start.isoformat(),
        "period_end": bill.period_end.isoformat(),
        "days": days,
        "units_kwh": str(units),
        "printed_total": _s(bill.printed_total),
        "calculated_total": _s(calculated),
        "difference": _s(difference),
        "daily_avg_kwh": str((units / days).quantize(TWO_DP, ROUND_HALF_UP)),
        "cost_per_kwh": _s(cost_per_kwh),
        "is_estimate": bool(calc.is_estimate) if calc else True,
        "source": bill.source,
        "regime_ids": [s.get("regime_id") for s in segments],
        "tariff_version_ids": list(calc.tariff_version_ids) if calc else [],
    }


def monthly_equivalent(units: Decimal, days: int) -> Decimal:
    """Units scaled to a 30-day month, for comparing against the 60/180 kWh regime edges."""
    return units * Decimal(30) / Decimal(days)


def pct_change(old: Decimal, new: Decimal) -> str | None:
    if old == 0:
        return None
    return str(((new - old) / old * 100).quantize(ONE_DP, ROUND_HALF_UP))


def compare_summaries(a: dict[str, Any], b: dict[str, Any]) -> dict[str, Any]:
    """Deltas are b − a. All arithmetic is Decimal on the summaries' strings."""
    ua, ub = Decimal(a["units_kwh"]), Decimal(b["units_kwh"])
    da, db = Decimal(a["daily_avg_kwh"]), Decimal(b["daily_avg_kwh"])
    ta = Decimal(a["calculated_total"]) if a["calculated_total"] else None
    tb = Decimal(b["calculated_total"]) if b["calculated_total"] else None
    ca = Decimal(a["cost_per_kwh"]) if a["cost_per_kwh"] else None
    cb = Decimal(b["cost_per_kwh"]) if b["cost_per_kwh"] else None
    keys: list[str] = []
    keys.append("units_up" if ub > ua else "units_down" if ub < ua else "units_same")
    ma, mb = monthly_equivalent(ua, a["days"]), monthly_equivalent(ub, b["days"])
    if (ma <= 60) != (mb <= 60):
        keys.append("crossed_60_regime")
    if (ma <= 180) != (mb <= 180):
        keys.append("crossed_180_regime")
    if b["days"] > a["days"]:
        keys.append("longer_period")
    elif b["days"] < a["days"]:
        keys.append("shorter_period")
    if a["tariff_version_ids"] != b["tariff_version_ids"]:
        keys.append("different_tariff_version")
    if a["is_estimate"] or b["is_estimate"]:
        keys.append("estimate_involved")
    return {
        "units": str(ub - ua),
        "units_pct": pct_change(ua, ub),
        "total": _s(tb - ta) if ta is not None and tb is not None else None,
        "total_pct": pct_change(ta, tb) if ta is not None and tb is not None else None,
        "daily_avg": str(db - da),
        "daily_avg_pct": pct_change(da, db),
        "cost_per_unit": _s(cb - ca) if ca is not None and cb is not None else None,
        "days": b["days"] - a["days"],
        "explanation_keys": keys,
    }


async def _raise_if_overlap(
    session: AsyncSession,
    premises_id: uuid.UUID,
    start: date,
    end: date,
    exclude_id: uuid.UUID | None = None,
) -> None:
    if end <= start or (end - start).days > 120:
        raise ApiError(422, "INVALID_PERIOD", "The billing period must be 1 to 120 days long.")
    existing = await repo.overlapping_bill(session, premises_id, start, end, exclude_id)
    if existing is not None:
        raise _overlap_error(existing)


def _overlap_error(existing: Bill | None) -> ApiError:
    details: dict[str, Any] = {}
    if existing is not None:
        details = {
            "existing_bill_id": str(existing.id),
            "existing_period_start": existing.period_start.isoformat(),
            "existing_period_end": existing.period_end.isoformat(),
        }
    return ApiError(
        409,
        "BILL_PERIOD_OVERLAP",
        "This billing period overlaps a bill you already saved for this home.",
        details,
    )


def _is_overlap(exc: IntegrityError) -> bool:
    return getattr(exc.orig, "sqlstate", None) == "23P01" or "exclusion" in str(exc.orig).lower()


def _q(value: Decimal | None) -> Decimal | None:
    return None if value is None else value.quantize(TWO_DP)


def _s(value: Decimal | None) -> str | None:
    return None if value is None else str(value)
