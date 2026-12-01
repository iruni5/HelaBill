"""Behavioural tests for the engine, using the TEST FIXTURE tariffs (not PUCSL rates)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

import pytest

from tariff_engine import (
    CalculationInput,
    InvalidInput,
    NoTariffForDate,
    TariffBook,
    UnknownCategory,
    calculate,
    parse_version,
    units_from_readings,
)
from tariff_engine.engine import W_SPLIT_RULE_UNVERIFIED, W_TARIFF_UNVERIFIED


def _calc(
    book: TariffBook, units: str, start: str = "2025-03-01", end: str = "2025-03-31", **kw: Any
) -> Any:
    return calculate(
        CalculationInput(
            category="DOMESTIC",
            period_start=date.fromisoformat(start),
            period_end=date.fromisoformat(end),
            units_kwh=Decimal(units),
        ),
        book,
        **kw,
    )


# ---------------------------------------------------------------- hand-worked cases


def test_zero_units_pays_first_block_fixed_charge_plus_levy(book: TariffBook) -> None:
    # fixed 100.00; SSCL 2.5 % of 100.00 = 2.50 → 102.50
    result = _calc(book, "0")
    assert result.total == Decimal("102.50")
    assert [li.label_key for li in result.line_items] == ["fixed_charge", "levy.SSCL"]
    assert result.is_estimate is False
    assert result.warnings == ()


def test_low_regime_two_blocks(book: TariffBook) -> None:
    # 30 × 5.00 = 150.00; 1 × 10.00 = 10.00; fixed (31–60 block) 200.00
    # SSCL 2.5 % × 360.00 = 9.00 → 369.00
    result = _calc(book, "31")
    amounts = {li.label_key: li.amount for li in result.line_items}
    assert amounts == {
        "block.0_30": Decimal("150.00"),
        "block.30_60": Decimal("10.00"),
        "fixed_charge": Decimal("200.00"),
        "levy.SSCL": Decimal("9.00"),
    }
    assert result.total == Decimal("369.00")


def test_regime_cliff_at_60_to_61(book: TariffBook) -> None:
    # 60 kWh: 150 + 300 + 200 = 650; levy 16.25 → 666.25
    # 61 kWh: high regime 60 × 20 = 1200; 1 × 25 = 25; fixed 400 → 1625; levy 40.625 → 40.63
    assert _calc(book, "60").total == Decimal("666.25")
    sixty_one = _calc(book, "61")
    assert sixty_one.total == Decimal("1665.63")
    assert sixty_one.segments[0].regime_id == "high"


def test_levy_rounds_half_up(book: TariffBook) -> None:
    # 1 kWh: 5.00 + 100.00 = 105.00; 2.5 % = 2.625 → 2.63 (half-up), total 107.63
    result = _calc(book, "1")
    assert result.line_items[-1].amount == Decimal("2.63")
    assert result.total == Decimal("107.63")


def test_highest_block_fixed_charge(book: TariffBook) -> None:
    # 181 kWh in the high regime reaches the 180+ block → fixed 2000.00
    result = _calc(book, "181")
    fixed = next(li for li in result.line_items if li.kind == "fixed")
    assert fixed.amount == Decimal("2000.00")


def test_line_items_sum_to_total_and_serialise_as_strings(book: TariffBook) -> None:
    result = _calc(book, "145.55")
    assert sum(li.amount for li in result.line_items) == result.total
    payload = result.to_dict()
    assert payload["total"] == str(result.total)
    assert all(isinstance(li["amount"], str) for li in payload["line_items"])  # type: ignore[union-attr]
    assert payload["input"]["days"] == 30  # type: ignore[index]
    assert payload["segments"][0]["regime_id"] == "high"  # type: ignore[index]


# ---------------------------------------------------------------- periods and versions


def test_31_day_period_scales_block_limits(book: TariffBook) -> None:
    # factor 31/30: low-regime limit 62 kWh, first block 0–31
    result = _calc(book, "62", start="2025-05-01", end="2025-06-01")
    assert result.segments[0].regime_id == "low"
    first = result.line_items[0]
    assert first.block_to == Decimal("31.00")
    assert first.units == Decimal("31.00")


def test_version_selected_by_date(book: TariffBook) -> None:
    a = _calc(book, "50")
    b = _calc(book, "50", start="2026-03-01", end="2026-03-31")
    assert a.tariff_version_ids == ("TEST-DOMESTIC-A",)
    assert b.tariff_version_ids == ("TEST-DOMESTIC-B",)
    assert a.total != b.total


def test_period_crossing_versions_is_split_pro_rata(book: TariffBook) -> None:
    result = _calc(book, "100", start="2025-12-17", end="2026-01-16")
    assert result.tariff_version_ids == ("TEST-DOMESTIC-A", "TEST-DOMESTIC-B")
    assert [s.days for s in result.segments] == [15, 15]
    assert sum(s.units_kwh for s in result.segments) == Decimal("100")
    assert result.segments[0].units_kwh == Decimal("50.00")


def test_split_with_unverified_split_policy_is_an_estimate(rules_a: dict[str, Any]) -> None:
    rules_b = _fixture_b_like(rules_a)
    rules_b["verification"]["policies_verified"].remove("cross_version_split")
    book = TariffBook([parse_version(rules_a), parse_version(rules_b)])
    result = _calc(book, "100", start="2025-12-17", end="2026-01-16")
    assert W_SPLIT_RULE_UNVERIFIED in result.warnings
    assert result.is_estimate


def test_whole_period_latest_version_policy(rules_a: dict[str, Any]) -> None:
    rules_b = _fixture_b_like(rules_a)
    rules_b["policies"]["cross_version_split"] = "whole_period_latest_version"
    book = TariffBook([parse_version(rules_a), parse_version(rules_b)])
    result = _calc(book, "100", start="2025-12-17", end="2026-01-16")
    assert result.tariff_version_ids == ("TEST-DOMESTIC-B2",)
    assert len(result.segments) == 1
    assert result.segments[0].days == 30


def test_draft_versions_are_ignored_unless_allowed(rules_a: dict[str, Any]) -> None:
    rules_a["verification"]["status"] = "draft"
    book = TariffBook([parse_version(rules_a)])
    with pytest.raises(NoTariffForDate):
        _calc(book, "50")
    result = _calc(book, "50", allow_draft=True)
    assert W_TARIFF_UNVERIFIED in result.warnings
    assert result.is_estimate


def test_verified_version_beats_overlapping_draft(rules_a: dict[str, Any]) -> None:
    draft = _fixture_b_like(rules_a)
    draft["id"] = "TEST-DRAFT"
    draft["effective_from"] = date(2025, 3, 15)
    draft["effective_to"] = None
    draft["verification"]["status"] = "draft"
    book = TariffBook([parse_version(rules_a), parse_version(draft)])
    result = _calc(book, "50", allow_draft=True)
    assert result.tariff_version_ids == ("TEST-DOMESTIC-A",)


def test_retired_versions_are_never_used(rules_a: dict[str, Any]) -> None:
    rules_a["verification"]["status"] = "retired"
    book = TariffBook([parse_version(rules_a)])
    with pytest.raises(NoTariffForDate):
        _calc(book, "50", allow_draft=True)


def test_gap_between_versions_raises(book: TariffBook) -> None:
    with pytest.raises(NoTariffForDate) as err:
        _calc(book, "50", start="2024-12-20", end="2025-01-10")
    assert err.value.details["date"] == "2024-12-20"


def test_unverified_policies_mark_estimate_only_when_relevant(rules_a: dict[str, Any]) -> None:
    rules_a["verification"]["policies_verified"] = ["fixed_charge_rule", "line_rounding"]
    book = TariffBook([parse_version(rules_a)])
    thirty = _calc(book, "50")
    assert thirty.warnings == ()  # scaling/proration are irrelevant for exactly 30 days
    thirty_one = _calc(book, "50", start="2025-05-01", end="2025-06-01")
    assert "POLICY_UNVERIFIED.period_scaling" in thirty_one.warnings
    assert "POLICY_UNVERIFIED.fixed_charge_proration" in thirty_one.warnings


# ---------------------------------------------------------------- alternative policies


def test_no_period_scaling(rules_a: dict[str, Any]) -> None:
    rules_a["policies"]["period_scaling"] = "none"
    book = TariffBook([parse_version(rules_a)])
    result = _calc(book, "62", start="2025-05-01", end="2025-06-01")
    assert result.segments[0].regime_id == "high"
    assert result.segments[0].scale_factor == Decimal(1)


def test_fixed_charge_prorated_by_days(rules_a: dict[str, Any]) -> None:
    rules_a["policies"]["fixed_charge_proration"] = "by_days"
    book = TariffBook([parse_version(rules_a)])
    result = _calc(book, "0", start="2025-03-01", end="2025-03-16")  # 15 days
    fixed = next(li for li in result.line_items if li.kind == "fixed")
    assert fixed.amount == Decimal("50.00")
    assert fixed.rate == Decimal("100.00")


def test_regime_flat_fixed_charge(rules_a: dict[str, Any]) -> None:
    rules_a["policies"]["fixed_charge_rule"] = "regime_flat"
    rules_a["regimes"][0]["fixed_charge"] = "150.00"
    rules_a["regimes"][1]["fixed_charge"] = "900.00"
    book = TariffBook([parse_version(rules_a)])
    fixed = next(li for li in _calc(book, "200").line_items if li.kind == "fixed")
    assert fixed.amount == Decimal("900.00")


def test_none_until_total_rounding(rules_a: dict[str, Any]) -> None:
    rules_a["policies"]["line_rounding"] = "none_until_total"
    book = TariffBook([parse_version(rules_a)])
    result = _calc(book, "1")
    assert result.line_items[-1].amount == Decimal("2.62500")
    assert result.total == Decimal("107.63")


@pytest.mark.parametrize(("base", "expected"), [("energy", "3.75"), ("fixed", "2.50")])
def test_levy_bases(rules_a: dict[str, Any], base: str, expected: str) -> None:
    rules_a["levies"][0]["base"] = base
    book = TariffBook([parse_version(rules_a)])
    result = _calc(book, "30")  # energy 150.00, fixed 100.00
    assert result.line_items[-1].amount == Decimal(expected)


# ---------------------------------------------------------------- failures


@pytest.mark.parametrize(
    ("units", "start", "end"),
    [
        ("-1", "2025-03-01", "2025-03-31"),
        ("10", "2025-03-01", "2025-03-01"),  # 0 days
        ("10", "2025-03-31", "2025-03-01"),  # negative days
        ("10", "2025-01-01", "2025-05-02"),  # 121 days
        ("10.555", "2025-03-01", "2025-03-31"),  # too many decimals
        ("NaN", "2025-03-01", "2025-03-31"),
    ],
)
def test_invalid_input_raises(book: TariffBook, units: str, start: str, end: str) -> None:
    with pytest.raises(InvalidInput):
        _calc(book, units, start=start, end=end)


def test_float_units_rejected(book: TariffBook) -> None:
    with pytest.raises(InvalidInput):
        calculate(
            CalculationInput("DOMESTIC", date(2025, 3, 1), date(2025, 3, 31), 10.0),  # type: ignore[arg-type]
            book,
        )


def test_unknown_category(book: TariffBook) -> None:
    with pytest.raises(UnknownCategory) as err:
        calculate(
            CalculationInput("INDUSTRIAL", date(2025, 3, 1), date(2025, 3, 31), Decimal(1)), book
        )
    assert err.value.code == "UNKNOWN_CATEGORY"


def test_120_day_period_is_allowed(book: TariffBook) -> None:
    assert _calc(book, "300", start="2025-05-01", end="2025-08-29").input.days == 120


# ---------------------------------------------------------------- readings


def test_units_from_readings() -> None:
    assert units_from_readings(1200, 1345) == (Decimal(145), False)
    assert units_from_readings(5, 5) == (Decimal(0), False)


def test_meter_rollover() -> None:
    assert units_from_readings(99950, 30, meter_digits=5) == (Decimal(80), True)


@pytest.mark.parametrize(
    ("prev", "curr", "digits"),
    [(-1, 5, None), (100, 50, None), (100, 50, 0), (123456, 5, 5), (10, 123456, 5)],
)
def test_invalid_readings(prev: int, curr: int, digits: int | None) -> None:
    with pytest.raises(InvalidInput):
        units_from_readings(prev, curr, meter_digits=digits)


# ---------------------------------------------------------------- book


def test_book_lookup(book: TariffBook) -> None:
    assert book.categories == ["DOMESTIC"]
    assert [v.id for v in book.versions("domestic")] == ["TEST-DOMESTIC-A", "TEST-DOMESTIC-B"]
    assert len(book.versions()) == 2
    assert book.get("TEST-DOMESTIC-B") is not None
    assert book.get("missing") is None


def test_adjacent_pieces_of_same_version_merge(rules_a: dict[str, Any]) -> None:
    # A retired version starting mid-period creates a boundary but is never chosen.
    retired = _fixture_b_like(rules_a)
    retired["id"] = "TEST-RETIRED"
    retired["effective_from"] = date(2025, 3, 10)
    retired["effective_to"] = None
    retired["verification"]["status"] = "draft"
    rules_a_v = parse_version(rules_a)
    book = TariffBook([rules_a_v, parse_version(retired)])
    pieces = book.select("DOMESTIC", date(2025, 3, 1), date(2025, 3, 31), allow_draft=True)
    assert [(p[0].id, p[1], p[2]) for p in pieces] == [
        ("TEST-DOMESTIC-A", date(2025, 3, 1), date(2025, 3, 31))
    ]


def _fixture_b_like(rules_a: dict[str, Any]) -> dict[str, Any]:
    import copy

    rules_b = copy.deepcopy(rules_a)
    rules_b["id"] = "TEST-DOMESTIC-B2"
    rules_b["effective_from"] = date(2026, 1, 1)
    rules_b["effective_to"] = None
    return rules_b


def test_policy_warning_is_not_duplicated_across_segments(rules_a: dict[str, Any]) -> None:
    rules_a["verification"]["policies_verified"] = ["fixed_charge_rule", "cross_version_split"]
    rules_b = _fixture_b_like(rules_a)
    book = TariffBook([parse_version(rules_a), parse_version(rules_b)])
    result = _calc(book, "100", start="2025-12-17", end="2026-01-16")
    assert result.warnings.count("POLICY_UNVERIFIED.line_rounding") == 1


def test_advisories_are_reported_once_and_make_an_estimate(rules_a: dict[str, Any]) -> None:
    rules_a["advisories"] = ["LEVIES_UNVERIFIED"]
    rules_b = _fixture_b_like(rules_a)
    book = TariffBook([parse_version(rules_a), parse_version(rules_b)])
    result = _calc(book, "100", start="2025-12-17", end="2026-01-16")
    assert result.warnings.count("LEVIES_UNVERIFIED") == 1
    assert result.is_estimate
