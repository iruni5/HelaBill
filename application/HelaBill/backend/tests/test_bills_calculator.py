"""Calculator, tariffs, bills, compare and analytics (M4 criteria).

Expected totals are hand-checked against the DRAFT PUCSL May-2026 table in
data/tariffs/LK-DOMESTIC-2026-05-11.yaml (levies excluded, LEVIES_UNVERIFIED):
  105 kWh / 30 d: 60×14 + 30×20 + 15×28 = 1,860.00 + fixed 1,000.00 = 2,860.00
  145 kWh / 30 d: 60×14 + 30×20 + 30×28 + 25×44 = 3,380.00 + 1,500.00 = 4,880.00
  190 kWh / 30 d: 180×32.50 + 10×100 = 6,850.00 + 2,500.00 = 9,350.00
   60 kWh / 30 d: 30×5 + 30×9 = 420.00 + 210.00 = 630.00
  180 kWh / 30 d: 60×14 + 30×20 + 30×28 + 60×44 = 4,920.00 + 1,500.00 = 6,420.00
  181 kWh / 30 d: 180×32.50 + 1×100 = 5,950.00 + 2,500.00 = 8,450.00
   45 kWh / 30 d: 30×5 + 15×9 = 285.00 + 210.00 = 495.00
"""

from __future__ import annotations

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

CALC = "/api/v1/calculator"


@pytest.mark.parametrize(
    ("units", "total"),
    [
        ("0", "80.00"),
        ("45", "495.00"),
        ("60", "630.00"),
        ("61", "1260.00"),
        ("105", "2860.00"),
        ("145", "4880.00"),
        ("180", "6420.00"),
        ("181", "8450.00"),
        ("190", "9350.00"),
    ],
)
async def test_calculator_matches_hand_checked_values(
    client: httpx.AsyncClient, units: str, total: str
) -> None:
    response = await client.post(
        CALC, json={"period_start": "2026-06-01", "period_end": "2026-07-01", "units_kwh": units}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["total"] == total
    assert body["is_estimate"] is True
    assert "TARIFF_UNVERIFIED" in body["warnings"] and "LEVIES_UNVERIFIED" in body["warnings"]
    assert body["tariff_versions"][0]["id"] == "LK-DOMESTIC-2026-05-11"
    assert body["tariff_versions"][0]["status"] == "draft"
    assert sum(float(li["amount"]) for li in body["line_items"]) == pytest.approx(float(total))


async def test_calculator_accepts_readings_and_older_versions(client: httpx.AsyncClient) -> None:
    # Oct-2025 draft table: 45 kWh → 30×4.50 + 15×8.00 = 255.00 + 210.00 = 465.00
    response = await client.post(
        CALC,
        json={
            "period_start": "2025-11-01",
            "period_end": "2025-12-01",
            "prev_reading": 1000,
            "curr_reading": 1045,
        },
    )
    assert response.json()["total"] == "465.00"
    assert response.json()["tariff_versions"][0]["id"] == "LK-DOMESTIC-2025-10-15"


async def test_period_crossing_11_may_2026_is_split(client: httpx.AsyncClient) -> None:
    response = await client.post(
        CALC, json={"period_start": "2026-04-26", "period_end": "2026-05-26", "units_kwh": "200"}
    )
    body = response.json()
    assert [v["id"] for v in body["tariff_versions"]] == [
        "LK-DOMESTIC-2026-04-01",
        "LK-DOMESTIC-2026-05-11",
    ]
    assert "SPLIT_RULE_UNVERIFIED" in body["warnings"]
    assert [s["days"] for s in body["segments"]] == [15, 15]


@pytest.mark.parametrize(
    ("payload", "code"),
    [
        (
            {"period_start": "2020-01-01", "period_end": "2020-01-31", "units_kwh": "50"},
            "NO_TARIFF_FOR_DATE",
        ),
        (
            {"period_start": "2026-06-01", "period_end": "2026-06-01", "units_kwh": "50"},
            "INVALID_INPUT",
        ),
        ({"period_start": "2026-06-01", "period_end": "2026-07-01"}, "INVALID_INPUT"),
        (
            {
                "period_start": "2026-06-01",
                "period_end": "2026-07-01",
                "prev_reading": 50,
                "curr_reading": 10,
            },
            "INVALID_READINGS",
        ),
        (
            {"period_start": "2026-06-01", "period_end": "2026-07-01", "units_kwh": 12.5},
            "VALIDATION_ERROR",
        ),
        (
            {"period_start": "2026-06-01", "period_end": "2026-07-01", "units_kwh": "-3"},
            "VALIDATION_ERROR",
        ),
        (
            {"period_start": "2026-06-01", "period_end": "2026-07-01", "units_kwh": "5000"},
            "UNITS_IMPLAUSIBLE",
        ),
        (
            {
                "category": "INDUSTRIAL",
                "period_start": "2026-06-01",
                "period_end": "2026-07-01",
                "units_kwh": "5",
            },
            "UNKNOWN_CATEGORY",
        ),
    ],
)
async def test_calculator_errors(
    client: httpx.AsyncClient, payload: dict[str, object], code: str
) -> None:
    response = await client.post(CALC, json=payload)
    assert response.status_code == 422
    assert response.json()["error"]["code"] == code


async def test_calculator_rate_limit(client: httpx.AsyncClient) -> None:
    body = {"period_start": "2026-06-01", "period_end": "2026-07-01", "units_kwh": "5"}
    codes = [(await client.post(CALC, json=body)).status_code for _ in range(61)]
    assert codes[:60] == [200] * 60
    assert codes[60] == 429


async def test_tariffs_are_public(client: httpx.AsyncClient) -> None:
    listing = (await client.get("/api/v1/tariffs")).json()
    assert {v["id"] for v in listing["items"]} >= {"LK-DOMESTIC-2026-05-11"}
    detail = (await client.get("/api/v1/tariffs/LK-DOMESTIC-2026-05-11")).json()
    assert [r["id"] for r in detail["regimes"]] == ["upto_60", "from_60_to_180", "above_180"]
    assert detail["advisories"] == ["LEVIES_UNVERIFIED"]
    assert (await client.get("/api/v1/tariffs/nope")).status_code == 404


async def test_bill_lifecycle(client: httpx.AsyncClient, user_a: dict[str, str]) -> None:
    created = await client.post(
        "/api/v1/bills",
        headers=user_a,
        json={
            "period_start": "2026-06-01",
            "period_end": "2026-07-01",
            "prev_reading": 1000,
            "curr_reading": 1105,
            "printed_total": "2930.00",
            "due_date": "2026-07-15",
        },
    )
    assert created.status_code == 201, created.text
    bill_id = created.json()["bill"]["id"]
    assert created.json()["calculation"]["total"] == "2860.00"
    detail = (await client.get(f"/api/v1/bills/{bill_id}", headers=user_a)).json()
    assert detail["summary"]["difference"] == "70.00"
    assert detail["bill"]["units_kwh"] == "105.00"

    patched = await client.patch(
        f"/api/v1/bills/{bill_id}", headers=user_a, json={"units_kwh": "145"}
    )
    assert patched.status_code == 200
    assert patched.json()["calculation"]["total"] == "4880.00"
    assert patched.json()["bill"]["prev_reading"] is None

    from app.db.session import sessionmaker

    async with sessionmaker()() as session:
        assert await session.scalar(text("select count(*) from calculations")) == 2
        with pytest.raises(DBAPIError, match="immutable"):
            await session.execute(text("update calculations set total = 0"))
        await session.rollback()

    assert (await client.delete(f"/api/v1/bills/{bill_id}", headers=user_a)).status_code == 204
    assert (await client.get(f"/api/v1/bills/{bill_id}", headers=user_a)).status_code == 404


async def test_readings_units_mismatch_and_rollover(
    client: httpx.AsyncClient, user_a: dict[str, str]
) -> None:
    mismatch = await client.post(
        "/api/v1/bills",
        headers=user_a,
        json={
            "period_start": "2026-06-01",
            "period_end": "2026-07-01",
            "prev_reading": 100,
            "curr_reading": 150,
            "units_kwh": "60",
        },
    )
    assert mismatch.json()["error"]["code"] == "READINGS_UNITS_MISMATCH"
    rolled = await client.post(
        "/api/v1/bills",
        headers=user_a,
        json={
            "period_start": "2026-06-01",
            "period_end": "2026-07-01",
            "prev_reading": 99950,
            "curr_reading": 30,
            "meter_digits": 5,
        },
    )
    assert rolled.status_code == 201
    assert rolled.json()["bill"]["meter_rollover"] is True
    assert rolled.json()["bill"]["units_kwh"] == "80.00"


async def test_overlapping_periods_rejected(
    client: httpx.AsyncClient, user_a: dict[str, str]
) -> None:
    first = await client.post(
        "/api/v1/bills",
        headers=user_a,
        json={"period_start": "2026-06-01", "period_end": "2026-07-01", "units_kwh": "50"},
    )
    assert first.status_code == 201
    # Adjacent period (starts on the previous end date) is fine: periods are half-open.
    adjacent = await client.post(
        "/api/v1/bills",
        headers=user_a,
        json={"period_start": "2026-07-01", "period_end": "2026-07-31", "units_kwh": "50"},
    )
    assert adjacent.status_code == 201
    overlap = await client.post(
        "/api/v1/bills",
        headers=user_a,
        json={"period_start": "2026-06-20", "period_end": "2026-07-10", "units_kwh": "50"},
    )
    assert overlap.status_code == 409
    error = overlap.json()["error"]
    assert error["code"] == "BILL_PERIOD_OVERLAP"
    assert error["details"]["existing_bill_id"] == first.json()["bill"]["id"]
    # A second home may have the same dates.
    home2 = (
        await client.post("/api/v1/premises", headers=user_a, json={"nickname": "Annex"})
    ).json()
    other = await client.post(
        "/api/v1/bills",
        headers=user_a,
        json={
            "premises_id": home2["id"],
            "period_start": "2026-06-20",
            "period_end": "2026-07-10",
            "units_kwh": "50",
        },
    )
    assert other.status_code == 201


async def test_history_pagination_compare_and_analytics(
    client: httpx.AsyncClient, user_a: dict[str, str]
) -> None:
    periods = [
        ("2026-06-01", "2026-07-01", "45"),
        ("2026-07-01", "2026-07-31", "105"),
        ("2026-07-31", "2026-08-30", "190"),
    ]
    ids = []
    for start, end, units in periods:
        response = await client.post(
            "/api/v1/bills",
            headers=user_a,
            json={"period_start": start, "period_end": end, "units_kwh": units},
        )
        ids.append(response.json()["bill"]["id"])
    page1 = (await client.get("/api/v1/bills?limit=2", headers=user_a)).json()
    assert [i["units_kwh"] for i in page1["items"]] == ["190.00", "105.00"]
    page2 = (
        await client.get(f"/api/v1/bills?limit=2&cursor={page1['next_cursor']}", headers=user_a)
    ).json()
    assert [i["units_kwh"] for i in page2["items"]] == ["45.00"]
    assert page2["next_cursor"] is None

    compare = (
        await client.get(f"/api/v1/bills/compare?a={ids[2]}&b={ids[1]}", headers=user_a)
    ).json()
    assert compare["a"]["units_kwh"] == "105.00"  # ordered chronologically
    assert compare["deltas"]["units"] == "85.00"
    assert compare["deltas"]["total"] == "6490.00"
    assert "crossed_180_regime" in compare["explanation_keys"]
    same = await client.get(f"/api/v1/bills/compare?a={ids[0]}&b={ids[0]}", headers=user_a)
    assert same.status_code == 422

    summary = (await client.get("/api/v1/analytics/summary", headers=user_a)).json()
    assert summary["bill_count"] == 3
    assert summary["latest_bill"]["units_kwh"] == "190.00"
    assert summary["change_vs_previous"]["units"] == "85.00"
    codes = {f["code"] for f in summary["flags"]}
    assert {"UNUSUAL_INCREASE", "CROSSED_180_REGIME", "ESTIMATE"} <= codes
    # 340 kWh over 90 days
    assert summary["avg_daily_kwh"] == "3.78"
    series = (await client.get("/api/v1/analytics/consumption", headers=user_a)).json()["points"]
    assert [p["units_kwh"] for p in series] == ["45.00", "105.00", "190.00"]
    assert all(p["is_estimate"] for p in series)


async def test_analytics_with_no_bills(client: httpx.AsyncClient, user_a: dict[str, str]) -> None:
    summary = (await client.get("/api/v1/analytics/summary", headers=user_a)).json()
    assert summary == {
        "latest_bill": None,
        "previous_bill": None,
        "change_vs_previous": None,
        "avg_daily_kwh": None,
        "avg_cost_per_kwh": None,
        "bill_count": 0,
        "has_demo_data": False,
        "flags": [],
    }
