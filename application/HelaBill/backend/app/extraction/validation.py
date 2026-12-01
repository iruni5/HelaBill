"""Cross-checks and confidence scoring (§5 stage 9 and "Confidence and statuses").

A failed check downgrades every field it involves to ``needs_review`` (via
check_factor 0.5), even if OCR was confident. ``confidence = min(source_conf,
pattern_score) × check_factor``; ≥ 0.90 → ok, otherwise needs_review.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation

from .normalise import KNOWN_CATEGORIES

OK_THRESHOLD = Decimal("0.90")
CHECK_FACTOR_FAIL = Decimal("0.5")
TOTAL_TOLERANCE = Decimal("1.00")
MAX_UNITS = Decimal(3000)


@dataclass(frozen=True)
class Check:
    rule: str
    passed: bool
    message: str
    fields: tuple[str, ...]

    def to_dict(self) -> dict[str, object]:
        return {
            "rule": self.rule,
            "passed": self.passed,
            "message": self.message,
            "fields": list(self.fields),
        }


def _dec(values: dict[str, str | None], name: str) -> Decimal | None:
    raw = values.get(name)
    if raw is None or raw == "":
        return None
    try:
        return Decimal(raw)
    except InvalidOperation:
        return None


def _date(values: dict[str, str | None], name: str) -> date | None:
    raw = values.get(name)
    if not raw:
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        return None


def run_checks(values: dict[str, str | None]) -> list[Check]:
    """Run every applicable rule on the current (possibly user-corrected) values."""
    checks: list[Check] = []
    prev, curr, units = (
        _dec(values, "prev_reading"),
        _dec(values, "curr_reading"),
        _dec(values, "units_kwh"),
    )
    if prev is not None and curr is not None and units is not None:
        if curr >= prev:
            passed = curr - prev == units
        else:  # roll-over: plausible only if the meter's digit count explains it
            digits = len(str(int(prev)))
            passed = Decimal(10**digits) - prev + curr == units
        checks.append(
            Check(
                "readings_match_units",
                passed,
                "Current minus previous reading equals the units."
                if passed
                else "Current minus previous reading does not equal the units.",
                ("prev_reading", "curr_reading", "units_kwh"),
            )
        )

    start, end = _date(values, "period_start"), _date(values, "period_end")
    if start is not None and end is not None:
        days = (end - start).days
        passed = 1 <= days <= 120
        stated = _dec(values, "billing_days")
        if passed and stated is not None and stated != days:
            passed = False
        typical = 20 <= days <= 45
        if not passed:
            message = "The billing dates or the number of days do not agree."
        elif not typical:
            # Allowed (1–120 days) but unusual: ask the user to look at the dates.
            message = (
                f"The billing period is {days} days, which is unusual. Please check the dates."
            )
        else:
            message = f"The billing period is {days} days."
        checks.append(
            Check(
                "period_sane",
                passed and typical,
                message,
                ("period_start", "period_end", "billing_days"),
            )
        )

    total = _dec(values, "total_payable")
    lines = [_dec(values, name) for name in ("energy_charge", "fixed_charge", "sscl", "arrears")]
    if total is not None and lines[0] is not None and lines[1] is not None:
        line_sum = sum((v for v in lines if v is not None), Decimal(0))
        passed = abs(line_sum - total) <= TOTAL_TOLERANCE
        checks.append(
            Check(
                "total_adds_up",
                passed,
                "The printed charges add up to the total."
                if passed
                else "The printed charges do not add up to the total.",
                ("total_payable", "energy_charge", "fixed_charge", "sscl", "arrears"),
            )
        )

    due = _date(values, "due_date")
    if due is not None and end is not None:
        passed = due >= end
        checks.append(
            Check(
                "due_after_period",
                passed,
                "The due date is after the billing period."
                if passed
                else "The due date is before the end of the billing period.",
                ("due_date",),
            )
        )

    category = values.get("tariff_category")
    if category:
        passed = category in KNOWN_CATEGORIES
        checks.append(
            Check(
                "category_known",
                passed,
                "The tariff category is supported."
                if passed
                else "Only the domestic tariff is supported at the moment.",
                ("tariff_category",),
            )
        )

    if units is not None:
        passed = Decimal(0) <= units <= MAX_UNITS
        checks.append(
            Check(
                "units_plausible",
                passed,
                "The units are in a normal range for a home."
                if passed
                else "The units are outside the normal range for a home (0–3,000 kWh).",
                ("units_kwh",),
            )
        )
    return checks


def failed_fields(checks: list[Check]) -> set[str]:
    return {name for check in checks if not check.passed for name in check.fields}


def score(source_conf: Decimal, pattern_score: Decimal, check_failed: bool) -> Decimal:
    factor = CHECK_FACTOR_FAIL if check_failed else Decimal(1)
    return (min(source_conf, pattern_score) * factor).quantize(Decimal("0.001"))


def status_for(confidence: Decimal) -> str:
    return "ok" if confidence >= OK_THRESHOLD else "needs_review"
