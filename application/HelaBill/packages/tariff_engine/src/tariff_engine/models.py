"""Immutable data model for tariff versions and calculation results (§6).

All money and unit values are ``Decimal``. They are serialised as strings in
:meth:`CalculationResult.to_dict` so they never pass through ``float``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from typing import Literal

# Allowed policy values. Each policy is UNVERIFIED until the tariff file lists it
# under verification.policies_verified (§6 "Billing rules that need evidence").
PERIOD_SCALING = ("scale_block_limits_by_days_over_30", "none")
FIXED_CHARGE_RULE = ("highest_block_reached", "regime_flat")
FIXED_CHARGE_PRORATION = ("none", "by_days")
LINE_ROUNDING = ("half_up_2dp", "none_until_total")
CROSS_VERSION_SPLIT = ("pro_rata_units_by_days", "whole_period_latest_version")
LEVY_BASES = ("energy", "fixed", "energy_plus_fixed")

POLICY_CHOICES: dict[str, tuple[str, ...]] = {
    "period_scaling": PERIOD_SCALING,
    "fixed_charge_rule": FIXED_CHARGE_RULE,
    "fixed_charge_proration": FIXED_CHARGE_PRORATION,
    "line_rounding": LINE_ROUNDING,
    "cross_version_split": CROSS_VERSION_SPLIT,
}

TariffStatus = Literal["draft", "verified", "retired"]


@dataclass(frozen=True)
class Block:
    """One consumption block for the base period. ``to_kwh`` None = unbounded."""

    from_kwh: Decimal
    to_kwh: Decimal | None
    energy_rate: Decimal
    fixed_charge: Decimal

    @property
    def label(self) -> str:
        upper = "plus" if self.to_kwh is None else _num(self.to_kwh)
        return f"{_num(self.from_kwh)}_{upper}"


@dataclass(frozen=True)
class Regime:
    """A set of blocks chosen by total consumption."""

    id: str
    max_kwh: Decimal | None
    min_kwh_exclusive: Decimal | None
    blocks: tuple[Block, ...]
    fixed_charge: Decimal | None = None  # used only by fixed_charge_rule=regime_flat


@dataclass(frozen=True)
class Levy:
    id: str
    rate: Decimal  # fraction, e.g. 0.025 for 2.5 %
    base: str


@dataclass(frozen=True)
class Policies:
    period_scaling: str
    fixed_charge_rule: str
    fixed_charge_proration: str
    line_rounding: str
    cross_version_split: str

    def as_dict(self) -> dict[str, str]:
        return {
            "period_scaling": self.period_scaling,
            "fixed_charge_rule": self.fixed_charge_rule,
            "fixed_charge_proration": self.fixed_charge_proration,
            "line_rounding": self.line_rounding,
            "cross_version_split": self.cross_version_split,
        }


@dataclass(frozen=True)
class TariffSource:
    title: str
    url: str
    pages: str
    retrieved: date | None


@dataclass(frozen=True)
class TariffVersion:
    id: str
    category: str
    effective_from: date
    effective_to: date | None  # exclusive; None = open-ended
    status: TariffStatus
    base_period_days: int
    regimes: tuple[Regime, ...]
    levies: tuple[Levy, ...]
    policies: Policies
    policies_verified: frozenset[str]
    source: TariffSource
    rules_sha256: str
    notes: str = ""
    # Warning codes always attached to results from this version (e.g. LEVIES_UNVERIFIED).
    advisories: tuple[str, ...] = ()

    def covers(self, day: date) -> bool:
        """True if ``day`` falls inside [effective_from, effective_to)."""
        if day < self.effective_from:
            return False
        return self.effective_to is None or day < self.effective_to


@dataclass(frozen=True)
class CalculationInput:
    category: str
    period_start: date
    period_end: date  # exclusive (same convention as daterange '[)' in the DB)
    units_kwh: Decimal

    @property
    def days(self) -> int:
        return (self.period_end - self.period_start).days


@dataclass(frozen=True)
class LineItem:
    label_key: str  # stable i18n key, e.g. "block.31_60", "fixed_charge", "levy.SSCL"
    kind: Literal["energy", "fixed", "levy"]
    amount: Decimal
    tariff_version_id: str
    segment: int
    units: Decimal | None = None
    rate: Decimal | None = None
    block_from: Decimal | None = None
    block_to: Decimal | None = None
    source_pages: str = ""
    policy_refs: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, object]:
        return {
            "label_key": self.label_key,
            "kind": self.kind,
            "amount": str(self.amount),
            "tariff_version_id": self.tariff_version_id,
            "segment": self.segment,
            "units": _opt(self.units),
            "rate": _opt(self.rate),
            "block_from": _opt(self.block_from),
            "block_to": _opt(self.block_to),
            "source_pages": self.source_pages,
            "policy_refs": list(self.policy_refs),
        }


@dataclass(frozen=True)
class Segment:
    """Part of the billing period priced by one tariff version."""

    index: int
    tariff_version_id: str
    start: date
    end: date
    days: int
    units_kwh: Decimal
    regime_id: str
    scale_factor: Decimal


@dataclass(frozen=True)
class CalculationResult:
    input: CalculationInput
    line_items: tuple[LineItem, ...]
    segments: tuple[Segment, ...]
    energy_total: Decimal
    fixed_total: Decimal
    levy_total: Decimal
    total: Decimal
    tariff_version_ids: tuple[str, ...]
    policies_used: dict[str, dict[str, str]]
    is_estimate: bool
    warnings: tuple[str, ...]
    engine_version: str
    extra: dict[str, object] = field(default_factory=dict)

    def to_dict(self) -> dict[str, object]:
        return {
            "input": {
                "category": self.input.category,
                "period_start": self.input.period_start.isoformat(),
                "period_end": self.input.period_end.isoformat(),
                "units_kwh": str(self.input.units_kwh),
                "days": self.input.days,
            },
            "line_items": [li.to_dict() for li in self.line_items],
            "segments": [
                {
                    "index": s.index,
                    "tariff_version_id": s.tariff_version_id,
                    "start": s.start.isoformat(),
                    "end": s.end.isoformat(),
                    "days": s.days,
                    "units_kwh": str(s.units_kwh),
                    "regime_id": s.regime_id,
                    "scale_factor": str(s.scale_factor),
                }
                for s in self.segments
            ],
            "energy_total": str(self.energy_total),
            "fixed_total": str(self.fixed_total),
            "levy_total": str(self.levy_total),
            "total": str(self.total),
            "tariff_version_ids": list(self.tariff_version_ids),
            "policies_used": self.policies_used,
            "is_estimate": self.is_estimate,
            "warnings": list(self.warnings),
            "engine_version": self.engine_version,
        }


def _num(value: Decimal) -> str:
    """Render a block edge without trailing zeros (30, 60.5)."""
    text = format(value.normalize(), "f")
    return text


def _opt(value: Decimal | None) -> str | None:
    return None if value is None else str(value)
