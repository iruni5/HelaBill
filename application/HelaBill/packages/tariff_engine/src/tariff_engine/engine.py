"""Deterministic tariff calculation (§6 "Algorithm").

Everything here is pure: no I/O, no clock, no floats. All arithmetic runs in a
local Decimal context with precision 28. Unverified billing rules are applied
as *named policies* taken from the tariff version, and every result records
which policies it relied on and whether that makes it an estimate.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Context, Decimal, localcontext

from .errors import InvalidInput, NoTariffForDate, UnknownCategory
from .models import (
    Block,
    CalculationInput,
    CalculationResult,
    LineItem,
    Regime,
    Segment,
    TariffVersion,
)

ENGINE_VERSION = "1.0.0"
MAX_PERIOD_DAYS = 120
TWO_DP = Decimal("0.01")
_CONTEXT = Context(prec=28, rounding=ROUND_HALF_UP)

# Warning codes (the UI translates these keys).
W_TARIFF_UNVERIFIED = "TARIFF_UNVERIFIED"
W_SPLIT_RULE_UNVERIFIED = "SPLIT_RULE_UNVERIFIED"
W_POLICY_UNVERIFIED = "POLICY_UNVERIFIED"  # suffixed: POLICY_UNVERIFIED.period_scaling


def units_from_readings(
    prev_reading: int, curr_reading: int, *, meter_digits: int | None = None
) -> tuple[Decimal, bool]:
    """Return ``(units, rolled_over)`` from two meter readings.

    A current reading below the previous one is an error unless ``meter_digits``
    is given, in which case it is treated as a meter roll-over (e.g. 99950 → 00030
    on a 5-digit meter gives 80 units).
    """
    if prev_reading < 0 or curr_reading < 0:
        raise InvalidInput("Meter readings cannot be negative")
    capacity: int | None = None
    if meter_digits is not None:
        if meter_digits <= 0:
            raise InvalidInput("meter_digits must be positive")
        capacity = 10**meter_digits
        if prev_reading >= capacity or curr_reading >= capacity:
            raise InvalidInput("Reading has more digits than the meter", meter_digits=meter_digits)
    if curr_reading >= prev_reading:
        return Decimal(curr_reading - prev_reading), False
    if capacity is None:
        raise InvalidInput(
            "Current reading is lower than the previous reading",
            prev_reading=prev_reading,
            curr_reading=curr_reading,
        )
    return Decimal(capacity - prev_reading + curr_reading), True


class TariffBook:
    """An in-memory collection of tariff versions, grouped by category."""

    def __init__(self, versions: Iterable[TariffVersion]) -> None:
        self._by_category: dict[str, list[TariffVersion]] = {}
        for version in versions:
            self._by_category.setdefault(version.category, []).append(version)
        for items in self._by_category.values():
            items.sort(key=lambda v: (v.effective_from, v.id))

    @property
    def categories(self) -> list[str]:
        return sorted(self._by_category)

    def versions(self, category: str | None = None) -> list[TariffVersion]:
        if category is None:
            return [v for c in self.categories for v in self._by_category[c]]
        return list(self._by_category.get(category.upper(), []))

    def get(self, version_id: str) -> TariffVersion | None:
        for version in self.versions():
            if version.id == version_id:
                return version
        return None

    def select(
        self, category: str, start: date, end: date, *, allow_draft: bool = False
    ) -> list[tuple[TariffVersion, date, date]]:
        """Split ``[start, end)`` into consecutive pieces, each priced by one version.

        Verified versions win over drafts; among equals the latest effective_from
        wins. Retired versions are never used. Raises :class:`NoTariffForDate` if
        any day is uncovered.
        """
        allowed = {"verified", "draft"} if allow_draft else {"verified"}
        candidates = [
            v
            for v in self._by_category.get(category.upper(), [])
            if v.status in allowed
            and v.effective_from < end
            and (v.effective_to is None or v.effective_to > start)
        ]
        pieces: list[tuple[TariffVersion, date, date]] = []
        cursor = start
        while cursor < end:
            covering = [v for v in candidates if v.covers(cursor)]
            if not covering:
                raise NoTariffForDate(
                    "No tariff version covers this date",
                    category=category.upper(),
                    date=cursor.isoformat(),
                )
            chosen = max(covering, key=lambda v: (v.status == "verified", v.effective_from))
            piece_end = end
            if chosen.effective_to is not None:
                piece_end = min(piece_end, chosen.effective_to)
            for other in candidates:
                if cursor < other.effective_from < piece_end:
                    piece_end = other.effective_from
            if pieces and pieces[-1][0].id == chosen.id:
                pieces[-1] = (chosen, pieces[-1][1], piece_end)
            else:
                pieces.append((chosen, cursor, piece_end))
            cursor = piece_end
        return pieces


@dataclass
class _SegmentResult:
    segment: Segment
    lines: list[LineItem]
    relevant_policies: set[str]


def calculate(
    calc_input: CalculationInput, book: TariffBook, *, allow_draft: bool = False
) -> CalculationResult:
    """Price one billing period. See §6 for the algorithm and policies."""
    with localcontext(_CONTEXT):
        _validate(calc_input, book)
        pieces = book.select(
            calc_input.category,
            calc_input.period_start,
            calc_input.period_end,
            allow_draft=allow_draft,
        )
        latest = pieces[-1][0]
        warnings: list[str] = []
        split = len(pieces) > 1
        if split and latest.policies.cross_version_split == "whole_period_latest_version":
            pieces = [(latest, calc_input.period_start, calc_input.period_end)]
        segment_units = _split_units(calc_input, pieces)

        results = [
            _price_segment(index, version, start, end, units)
            for index, ((version, start, end), units) in enumerate(
                zip(pieces, segment_units, strict=True)
            )
        ]
        if split:
            for result in results:
                result.relevant_policies.add("cross_version_split")
            if "cross_version_split" not in latest.policies_verified:
                warnings.append(W_SPLIT_RULE_UNVERIFIED)

        used_versions = _unique_versions(v for v, _, _ in pieces)
        if any(v.status != "verified" for v in used_versions):
            warnings.append(W_TARIFF_UNVERIFIED)
        for version in used_versions:
            for advisory in version.advisories:
                if advisory not in warnings:
                    warnings.append(advisory)
        for result in results:
            version = next(v for v in used_versions if v.id == result.segment.tariff_version_id)
            for policy in sorted(result.relevant_policies):
                if policy == "cross_version_split":
                    continue
                if policy not in version.policies_verified:
                    code = f"{W_POLICY_UNVERIFIED}.{policy}"
                    if code not in warnings:
                        warnings.append(code)

        lines = [line for result in results for line in result.lines]
        energy_total = sum((li.amount for li in lines if li.kind == "energy"), Decimal(0))
        fixed_total = sum((li.amount for li in lines if li.kind == "fixed"), Decimal(0))
        levy_total = sum((li.amount for li in lines if li.kind == "levy"), Decimal(0))
        total = (energy_total + fixed_total + levy_total).quantize(TWO_DP)

        return CalculationResult(
            input=calc_input,
            line_items=tuple(lines),
            segments=tuple(r.segment for r in results),
            energy_total=energy_total,
            fixed_total=fixed_total,
            levy_total=levy_total,
            total=total,
            tariff_version_ids=tuple(v.id for v in used_versions),
            policies_used={v.id: v.policies.as_dict() for v in used_versions},
            is_estimate=bool(warnings),
            warnings=tuple(warnings),
            engine_version=ENGINE_VERSION,
        )


# --------------------------------------------------------------------------- internals


def _validate(calc_input: CalculationInput, book: TariffBook) -> None:
    if calc_input.category.upper() not in book.categories:
        raise UnknownCategory("Unknown tariff category", category=calc_input.category)
    days = calc_input.days
    if days < 1:
        raise InvalidInput("period_end must be after period_start", days=days)
    if days > MAX_PERIOD_DAYS:
        raise InvalidInput(f"Billing period cannot exceed {MAX_PERIOD_DAYS} days", days=days)
    units = calc_input.units_kwh
    if not isinstance(units, Decimal) or not units.is_finite():
        raise InvalidInput("units_kwh must be a finite Decimal")
    if units < 0:
        raise InvalidInput("units_kwh cannot be negative")
    if units != units.quantize(TWO_DP):
        raise InvalidInput("units_kwh may have at most 2 decimal places")


def _split_units(
    calc_input: CalculationInput, pieces: list[tuple[TariffVersion, date, date]]
) -> list[Decimal]:
    """Policy ``pro_rata_units_by_days``: share units by days; last piece takes the rest."""
    if len(pieces) == 1:
        return [calc_input.units_kwh]
    total_days = Decimal(calc_input.days)
    shares: list[Decimal] = []
    for _version, start, end in pieces[:-1]:
        share = calc_input.units_kwh * Decimal((end - start).days) / total_days
        shares.append(share.quantize(TWO_DP))
    shares.append(calc_input.units_kwh - sum(shares, Decimal(0)))
    return shares


def _scaled(value: Decimal | None, factor: Decimal) -> Decimal | None:
    return None if value is None else (value * factor).quantize(TWO_DP)


def _choose_regime(version: TariffVersion, units: Decimal, factor: Decimal) -> Regime:
    for regime in version.regimes:
        low = _scaled(regime.min_kwh_exclusive, factor)
        high = _scaled(regime.max_kwh, factor)
        if (low is None or units > low) and (high is None or units <= high):
            return regime
    raise AssertionError("loader guarantees regimes cover every value")  # pragma: no cover


def _round(amount: Decimal, version: TariffVersion) -> Decimal:
    if version.policies.line_rounding == "half_up_2dp":
        return amount.quantize(TWO_DP, rounding=ROUND_HALF_UP)
    return amount


def _price_segment(
    index: int, version: TariffVersion, start: date, end: date, units: Decimal
) -> _SegmentResult:
    days = (end - start).days
    policies = version.policies
    relevant = {"fixed_charge_rule", "line_rounding"}
    if days != version.base_period_days:
        relevant.update({"period_scaling", "fixed_charge_proration"})
    factor = (
        Decimal(days) / Decimal(version.base_period_days)
        if policies.period_scaling == "scale_block_limits_by_days_over_30"
        else Decimal(1)
    )
    regime = _choose_regime(version, units, factor)
    lines: list[LineItem] = []
    reached: Block = regime.blocks[0]
    energy_sum = Decimal(0)

    for block in regime.blocks:
        low = _scaled(block.from_kwh, factor)
        high = _scaled(block.to_kwh, factor)
        assert low is not None
        upper = units if high is None else min(units, high)
        in_block = upper - low
        if in_block <= 0:
            continue
        reached = block
        amount = _round(in_block * block.energy_rate, version)
        energy_sum += amount
        lines.append(
            LineItem(
                label_key=f"block.{block.label}",
                kind="energy",
                amount=amount,
                tariff_version_id=version.id,
                segment=index,
                units=in_block,
                rate=block.energy_rate,
                block_from=low,
                block_to=high,
                source_pages=version.source.pages,
                policy_refs=("period_scaling", "line_rounding"),
            )
        )

    if policies.fixed_charge_rule == "highest_block_reached":
        fixed_base = reached.fixed_charge
    else:
        assert regime.fixed_charge is not None  # loader guarantees this
        fixed_base = regime.fixed_charge
    fixed = fixed_base
    if policies.fixed_charge_proration == "by_days":
        fixed = fixed_base * Decimal(days) / Decimal(version.base_period_days)
    fixed = _round(fixed, version)
    lines.append(
        LineItem(
            label_key="fixed_charge",
            kind="fixed",
            amount=fixed,
            tariff_version_id=version.id,
            segment=index,
            rate=fixed_base,
            source_pages=version.source.pages,
            policy_refs=("fixed_charge_rule", "fixed_charge_proration", "line_rounding"),
        )
    )

    for levy in version.levies:
        base = {
            "energy": energy_sum,
            "fixed": fixed,
            "energy_plus_fixed": energy_sum + fixed,
        }[levy.base]
        lines.append(
            LineItem(
                label_key=f"levy.{levy.id}",
                kind="levy",
                amount=_round(base * levy.rate, version),
                tariff_version_id=version.id,
                segment=index,
                rate=levy.rate,
                source_pages=version.source.pages,
                policy_refs=("line_rounding",),
            )
        )

    segment = Segment(
        index=index,
        tariff_version_id=version.id,
        start=start,
        end=end,
        days=days,
        units_kwh=units,
        regime_id=regime.id,
        scale_factor=factor,
    )
    return _SegmentResult(segment=segment, lines=lines, relevant_policies=relevant)


def _unique_versions(versions: Iterable[TariffVersion]) -> list[TariffVersion]:
    seen: dict[str, TariffVersion] = {}
    for version in versions:
        seen.setdefault(version.id, version)
    return list(seen.values())
