"""Load and validate tariff version rule sets (YAML or already-parsed dicts).

Validation is strict on purpose: a rule set that loads is one the engine can
price without guessing. Monetary values must be quoted strings (or integers) so
that YAML never turns ``4.10`` into a binary float.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, cast

import yaml

from .errors import RulesIncomplete, RulesInvalid
from .models import (
    LEVY_BASES,
    POLICY_CHOICES,
    Block,
    Levy,
    Policies,
    Regime,
    TariffSource,
    TariffStatus,
    TariffVersion,
)

PLACEHOLDER_MARKERS = ("<TRANSCRIBE", "<VERIFY")
STATUSES: tuple[TariffStatus, ...] = ("draft", "verified", "retired")


def rules_sha256(rules: Mapping[str, Any]) -> str:
    """Stable hash of a rule set, used to compare Git YAML with the DB copy (§3)."""
    canonical = json.dumps(rules, sort_keys=True, default=str, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def find_placeholders(node: object, path: str = "") -> list[str]:
    """Return the paths of every <TRANSCRIBE>/<VERIFY> placeholder in ``node``."""
    found: list[str] = []
    if isinstance(node, str):
        if any(marker in node for marker in PLACEHOLDER_MARKERS):
            found.append(path or "<root>")
    elif isinstance(node, Mapping):
        for key, value in node.items():
            found.extend(find_placeholders(value, f"{path}.{key}" if path else str(key)))
    elif isinstance(node, list):
        for i, value in enumerate(node):
            found.extend(find_placeholders(value, f"{path}[{i}]"))
    return found


def parse_version(rules: Mapping[str, Any]) -> TariffVersion:
    """Validate a rule-set mapping and build a :class:`TariffVersion`."""
    if not isinstance(rules, Mapping):
        raise RulesInvalid("Rule set must be a mapping")
    placeholders = find_placeholders(rules)
    if placeholders:
        raise RulesIncomplete(
            "Rule set still contains placeholders that must be transcribed and verified",
            fields=placeholders,
        )

    version_id = _req_str(rules, "id")
    category = _req_str(rules, "category").upper()
    effective_from = _date(rules.get("effective_from"), "effective_from")
    raw_to = rules.get("effective_to")
    effective_to = None if raw_to is None else _date(raw_to, "effective_to")
    if effective_to is not None and effective_to <= effective_from:
        raise RulesInvalid("effective_to must be after effective_from", id=version_id)

    base_days = rules.get("base_period_days")
    if not isinstance(base_days, int) or isinstance(base_days, bool) or base_days <= 0:
        raise RulesInvalid("base_period_days must be a positive integer")

    regimes = _parse_regimes(rules.get("regimes"))
    levies = tuple(_parse_levy(item, i) for i, item in enumerate(_list(rules, "levies", [])))
    policies = _parse_policies(rules.get("policies"))

    verification = rules.get("verification") or {}
    if not isinstance(verification, Mapping):
        raise RulesInvalid("verification must be a mapping")
    status = verification.get("status", "draft")
    if status not in STATUSES:
        raise RulesInvalid(f"verification.status must be one of {STATUSES}")
    verified_policies = verification.get("policies_verified") or []
    if not isinstance(verified_policies, list) or any(
        p not in POLICY_CHOICES for p in verified_policies
    ):
        raise RulesInvalid("verification.policies_verified must list known policy names")

    if policies.fixed_charge_rule == "regime_flat":
        for regime in regimes:
            if regime.fixed_charge is None:
                raise RulesInvalid(
                    "fixed_charge_rule=regime_flat needs fixed_charge on every regime",
                    regime=regime.id,
                )

    source_raw = rules.get("source") or {}
    if not isinstance(source_raw, Mapping):
        raise RulesInvalid("source must be a mapping")
    retrieved_raw = source_raw.get("retrieved")
    source = TariffSource(
        title=str(source_raw.get("title", "")),
        url=str(source_raw.get("url", "")),
        pages=str(source_raw.get("pages", "")),
        retrieved=None if retrieved_raw is None else _date(retrieved_raw, "source.retrieved"),
    )

    advisories = rules.get("advisories") or []
    if not isinstance(advisories, list) or not all(
        isinstance(a, str) and a.replace("_", "").isalnum() and a.isupper() for a in advisories
    ):
        raise RulesInvalid("advisories must be a list of UPPER_SNAKE_CASE warning codes")

    return TariffVersion(
        id=version_id,
        category=category,
        effective_from=effective_from,
        effective_to=effective_to,
        status=cast(TariffStatus, status),
        base_period_days=base_days,
        regimes=regimes,
        levies=levies,
        policies=policies,
        policies_verified=frozenset(verified_policies),
        source=source,
        rules_sha256=rules_sha256(rules),
        notes=str(rules.get("notes") or ""),
        advisories=tuple(advisories),
    )


@dataclass(frozen=True)
class LoadProblem:
    path: str
    code: str
    message: str


def load_file(path: str | Path) -> TariffVersion:
    """Load one YAML tariff file."""
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return parse_version(data)


def load_directory(directory: str | Path) -> tuple[list[TariffVersion], list[LoadProblem]]:
    """Load every ``*.yaml`` file; incomplete or invalid files are reported, not raised."""
    versions: list[TariffVersion] = []
    problems: list[LoadProblem] = []
    for path in sorted(Path(directory).glob("*.yaml")):
        try:
            versions.append(load_file(path))
        except RulesInvalid as exc:
            problems.append(LoadProblem(str(path), exc.code, exc.message))
        except yaml.YAMLError as exc:
            problems.append(LoadProblem(str(path), RulesInvalid.code, f"YAML error: {exc}"))
    return versions, problems


# --------------------------------------------------------------------------- helpers


def _req_str(data: Mapping[str, Any], key: str) -> str:
    value = data.get(key)
    if not isinstance(value, str) or not value.strip():
        raise RulesInvalid(f"'{key}' must be a non-empty string")
    return value.strip()


def _date(value: object, name: str) -> date:
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return date.fromisoformat(value)
        except ValueError as exc:
            raise RulesInvalid(f"'{name}' must be an ISO date (YYYY-MM-DD)") from exc
    raise RulesInvalid(f"'{name}' must be an ISO date (YYYY-MM-DD)")


def _list(data: Mapping[str, Any], key: str, default: list[Any] | None = None) -> list[Any]:
    value = data.get(key, default)
    if not isinstance(value, list):
        raise RulesInvalid(f"'{key}' must be a list")
    return value


def money(value: object, name: str) -> Decimal:
    """Parse a non-negative decimal from a string or int. Floats are rejected."""
    if isinstance(value, (bool, float)):
        raise RulesInvalid(f"'{name}' must be a quoted decimal string, not a float")
    if isinstance(value, int):
        result = Decimal(value)
    elif isinstance(value, str):
        try:
            result = Decimal(value.strip())
        except InvalidOperation as exc:
            raise RulesInvalid(f"'{name}' is not a decimal number") from exc
    else:
        raise RulesInvalid(f"'{name}' must be a decimal string")
    if not result.is_finite() or result < 0:
        raise RulesInvalid(f"'{name}' must be a finite, non-negative number")
    return result


def _parse_regimes(raw: object) -> tuple[Regime, ...]:
    if not isinstance(raw, list) or not raw:
        raise RulesInvalid("'regimes' must be a non-empty list")
    regimes: list[Regime] = []
    for i, item in enumerate(raw):
        if not isinstance(item, Mapping):
            raise RulesInvalid(f"regimes[{i}] must be a mapping")
        regime_id = _req_str(item, "id")
        cond = item.get("applies_when") or {}
        if not isinstance(cond, Mapping):
            raise RulesInvalid(f"regimes[{i}].applies_when must be a mapping")
        max_kwh = None if "max_kwh" not in cond else money(cond["max_kwh"], "max_kwh")
        min_excl = (
            None
            if "min_kwh_exclusive" not in cond
            else money(cond["min_kwh_exclusive"], "min_kwh_exclusive")
        )
        blocks = _parse_blocks(item.get("blocks"), regime_id)
        last_to = blocks[-1].to_kwh
        if max_kwh is None and last_to is not None:
            raise RulesInvalid(f"regime '{regime_id}' is unbounded, so its last block must be")
        if max_kwh is not None and last_to is not None and last_to < max_kwh:
            raise RulesInvalid(f"regime '{regime_id}' blocks stop before max_kwh")
        flat = item.get("fixed_charge")
        regimes.append(
            Regime(
                id=regime_id,
                max_kwh=max_kwh,
                min_kwh_exclusive=min_excl,
                blocks=blocks,
                fixed_charge=None if flat is None else money(flat, "fixed_charge"),
            )
        )
    _check_regime_coverage(regimes)
    return tuple(regimes)


def _check_regime_coverage(regimes: Iterable[Regime]) -> None:
    """Every consumption value must match exactly one regime."""
    ordered = sorted(
        regimes,
        key=lambda r: Decimal(-1) if r.min_kwh_exclusive is None else r.min_kwh_exclusive,
    )
    expected_lower: Decimal | None = None
    for position, regime in enumerate(ordered):
        if position == 0:
            if regime.min_kwh_exclusive is not None:
                raise RulesInvalid("regimes must start at 0 kWh")
        elif regime.min_kwh_exclusive != expected_lower:
            raise RulesInvalid("regimes must be contiguous and must not overlap")
        if regime.max_kwh is None and position != len(ordered) - 1:
            raise RulesInvalid("only the highest regime may be unbounded")
        expected_lower = regime.max_kwh
    if expected_lower is not None:
        raise RulesInvalid("the highest regime must be unbounded")


def _parse_blocks(raw: object, regime_id: str) -> tuple[Block, ...]:
    if not isinstance(raw, list) or not raw:
        raise RulesInvalid(f"regime '{regime_id}' must have a non-empty 'blocks' list")
    blocks: list[Block] = []
    expected_from = Decimal(0)
    for i, item in enumerate(raw):
        where = f"regime '{regime_id}' block {i}"
        if not isinstance(item, Mapping):
            raise RulesInvalid(f"{where} must be a mapping")
        start = money(item.get("from"), f"{where}.from")
        if start != expected_from:
            raise RulesInvalid(f"{where} must start at {expected_from} (blocks are contiguous)")
        end_raw = item.get("to")
        end = None if end_raw is None else money(end_raw, f"{where}.to")
        if end is not None and end <= start:
            raise RulesInvalid(f"{where}: 'to' must be greater than 'from'")
        if end is None and i != len(raw) - 1:
            raise RulesInvalid(f"{where}: only the last block may be unbounded")
        blocks.append(
            Block(
                from_kwh=start,
                to_kwh=end,
                energy_rate=money(item.get("energy_rate"), f"{where}.energy_rate"),
                fixed_charge=money(item.get("fixed_charge", "0"), f"{where}.fixed_charge"),
            )
        )
        if end is not None:
            expected_from = end
    return tuple(blocks)


def _parse_levy(item: object, index: int) -> Levy:
    if not isinstance(item, Mapping):
        raise RulesInvalid(f"levies[{index}] must be a mapping")
    base = item.get("base")
    if base not in LEVY_BASES:
        raise RulesInvalid(f"levies[{index}].base must be one of {LEVY_BASES}")
    rate = money(item.get("rate"), f"levies[{index}].rate")
    if rate > 1:
        raise RulesInvalid(f"levies[{index}].rate is a fraction (0.025 = 2.5 %), not a percent")
    return Levy(id=_req_str(item, "id"), rate=rate, base=str(base))


def _parse_policies(raw: object) -> Policies:
    if not isinstance(raw, Mapping):
        raise RulesInvalid("'policies' must be a mapping")
    values: dict[str, str] = {}
    for name, choices in POLICY_CHOICES.items():
        value = raw.get(name)
        if value not in choices:
            raise RulesInvalid(f"policies.{name} must be one of {choices}")
        values[name] = str(value)
    return Policies(**values)
