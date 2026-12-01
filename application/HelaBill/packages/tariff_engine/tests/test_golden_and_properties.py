"""Golden cases (eval/golden/tariff_cases.yaml) and Hypothesis property tests."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal
from typing import Any

import pytest
import yaml
from hypothesis import given, settings
from hypothesis import strategies as st

from tariff_engine import CalculationInput, TariffBook, calculate

from .conftest import GOLDEN

CASES: list[dict[str, Any]] = yaml.safe_load(GOLDEN.read_text(encoding="utf-8"))["cases"]


def test_golden_file_has_at_least_40_cases() -> None:
    assert len(CASES) >= 40


@pytest.mark.parametrize("case", CASES, ids=[c["id"] for c in CASES])
def test_golden_case(book: TariffBook, case: dict[str, Any]) -> None:
    result = calculate(
        CalculationInput(
            category="DOMESTIC",
            period_start=date.fromisoformat(case["period_start"]),
            period_end=date.fromisoformat(case["period_end"]),
            units_kwh=Decimal(case["units_kwh"]),
        ),
        book,
    )
    assert str(result.total) == case["expected_total"]
    assert list(result.tariff_version_ids) == case["expected_versions"]


units_strategy = st.decimals(min_value=0, max_value=3000, places=2, allow_nan=False)
start_strategy = st.dates(min_value=date(2025, 1, 1), max_value=date(2026, 12, 31))
days_strategy = st.integers(min_value=1, max_value=120)


def _run(book: TariffBook, units: Decimal, start: date, days: int) -> Any:
    return calculate(CalculationInput("DOMESTIC", start, start + timedelta(days=days), units), book)


@settings(max_examples=300, deadline=None)
@given(units=units_strategy, start=start_strategy, days=days_strategy)
def test_line_items_always_sum_to_total(
    book: TariffBook, units: Decimal, start: date, days: int
) -> None:
    result = _run(book, units, start, days)
    assert sum(li.amount for li in result.line_items) == result.total
    assert result.total >= 0
    assert result.total == result.total.quantize(Decimal("0.01"))


@settings(max_examples=300, deadline=None)
@given(units=units_strategy, start=start_strategy, days=days_strategy)
def test_more_units_never_cost_less_within_a_regime(
    book: TariffBook, units: Decimal, start: date, days: int
) -> None:
    lower = _run(book, units, start, days)
    higher = _run(book, units + Decimal("0.01"), start, days)
    if [s.regime_id for s in lower.segments] == [s.regime_id for s in higher.segments]:
        assert higher.total >= lower.total


@settings(max_examples=100, deadline=None)
@given(units=units_strategy, start=start_strategy, days=days_strategy)
def test_result_is_deterministic_and_independent_of_string_form(
    book: TariffBook, units: Decimal, start: date, days: int
) -> None:
    first = _run(book, units, start, days)
    second = _run(book, Decimal(str(units) + "0") if "." in str(units) else units, start, days)
    assert first.total == second.total
    assert first.to_dict()["line_items"] == _run(book, units, start, days).to_dict()["line_items"]
