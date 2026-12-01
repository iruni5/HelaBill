"""Consumption analytics (§1 module F, §4 /analytics/*).

Reads only confirmed bills and their stored engine results; nothing is invented.
A user with one bill gets no change figures; flags say what is unusual and why.
"""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.db import repositories as repo
from app.services.bills import bill_summary, compare_summaries, monthly_equivalent

UNUSUAL_CHANGE_PCT = Decimal(30)  # daily-average change that counts as unusual
PRINTED_TOLERANCE = Decimal("1.00")  # §5 "Total adds up" tolerance


async def _all_summaries(
    session: AsyncSession,
    user_id: uuid.UUID,
    premises_id: uuid.UUID | None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> list[dict[str, Any]]:
    bills = await repo.list_bills(
        session,
        user_id,
        premises_id=premises_id,
        date_from=date_from,
        date_to=date_to,
        limit=500,
        newest_first=False,
    )
    calcs = await repo.latest_calculations_for(session, user_id, [b.id for b in bills])
    return [bill_summary(b, calcs.get(b.id)) for b in bills]


async def summary(
    session: AsyncSession, user_id: uuid.UUID, premises_id: uuid.UUID | None
) -> dict[str, Any]:
    items = await _all_summaries(session, user_id, premises_id)
    latest = items[-1] if items else None
    previous = items[-2] if len(items) >= 2 else None
    flags: list[dict[str, Any]] = []
    change = None

    if latest and previous:
        delta = compare_summaries(previous, latest)
        change = {
            k: delta[k]
            for k in ("units", "units_pct", "total", "total_pct", "daily_avg", "daily_avg_pct")
        }
        pct = Decimal(delta["daily_avg_pct"]) if delta["daily_avg_pct"] is not None else None
        if pct is not None and pct >= UNUSUAL_CHANGE_PCT:
            flags.append(
                {
                    "code": "UNUSUAL_INCREASE",
                    "severity": "warn",
                    "params": {"pct": delta["daily_avg_pct"]},
                }
            )
        elif pct is not None and pct <= -UNUSUAL_CHANGE_PCT:
            flags.append(
                {
                    "code": "UNUSUAL_DECREASE",
                    "severity": "info",
                    "params": {"pct": delta["daily_avg_pct"]},
                }
            )
        prev_m = monthly_equivalent(Decimal(previous["units_kwh"]), previous["days"])
        last_m = monthly_equivalent(Decimal(latest["units_kwh"]), latest["days"])
        for edge, code in (
            (Decimal(60), "CROSSED_60_REGIME"),
            (Decimal(180), "CROSSED_180_REGIME"),
        ):
            if (prev_m <= edge) != (last_m <= edge):
                flags.append(
                    {
                        "code": code,
                        "severity": "warn" if last_m > edge else "info",
                        "params": {
                            "direction": "up" if last_m > edge else "down",
                            "edge_kwh": str(edge),
                        },
                    }
                )

    if latest:
        if (
            latest["difference"] is not None
            and abs(Decimal(latest["difference"])) > PRINTED_TOLERANCE
        ):
            flags.append(
                {
                    "code": "PRINTED_TOTAL_DIFFERS",
                    "severity": "warn",
                    "params": {"difference": latest["difference"]},
                }
            )
        if latest["is_estimate"]:
            flags.append({"code": "ESTIMATE", "severity": "info", "params": {}})

    total_units = sum((Decimal(i["units_kwh"]) for i in items), Decimal(0))
    total_days = sum(i["days"] for i in items)
    priced = [i for i in items if i["calculated_total"] is not None]
    priced_units = sum((Decimal(i["units_kwh"]) for i in priced), Decimal(0))
    priced_total = sum((Decimal(i["calculated_total"]) for i in priced), Decimal(0))

    return {
        "latest_bill": latest,
        "previous_bill": previous,
        "change_vs_previous": change,
        "avg_daily_kwh": str((total_units / total_days).quantize(Decimal("0.01")))
        if total_days
        else None,
        "avg_cost_per_kwh": str((priced_total / priced_units).quantize(Decimal("0.01")))
        if priced_units > 0
        else None,
        "bill_count": len(items),
        "has_demo_data": any(i["source"] == "synthetic" for i in items),
        "flags": flags,
    }


async def consumption_points(
    session: AsyncSession,
    user_id: uuid.UUID,
    premises_id: uuid.UUID | None,
    date_from: date | None,
    date_to: date | None,
) -> list[dict[str, Any]]:
    items = await _all_summaries(session, user_id, premises_id, date_from, date_to)
    return [
        {
            "bill_id": i["id"],
            "period_start": i["period_start"],
            "period_end": i["period_end"],
            "days": i["days"],
            "units_kwh": i["units_kwh"],
            "daily_avg": i["daily_avg_kwh"],
            "total": i["calculated_total"],
            "is_estimate": i["is_estimate"],
            "source": i["source"],
        }
        for i in items
    ]
