from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

import pytest

from tariff_engine import RulesIncomplete, RulesInvalid, load_directory, parse_version, rules_sha256
from tariff_engine.loader import find_placeholders, money


def test_parses_fixture(rules_a: dict[str, Any]) -> None:
    version = parse_version(rules_a)
    assert version.id == "TEST-DOMESTIC-A"
    assert version.category == "DOMESTIC"
    assert version.effective_to == date(2026, 1, 1)
    assert [r.id for r in version.regimes] == ["low", "high"]
    assert version.regimes[1].blocks[-1].to_kwh is None
    assert version.levies[0].id == "SSCL"
    assert version.status == "verified"
    assert len(version.rules_sha256) == 64
    assert version.regimes[0].blocks[1].label == "30_60"
    assert version.regimes[1].blocks[-1].label == "180_plus"


def test_hash_is_stable_and_order_independent(rules_a: dict[str, Any]) -> None:
    reordered = dict(reversed(list(rules_a.items())))
    assert rules_sha256(rules_a) == rules_sha256(reordered)


def test_iso_strings_are_accepted_for_dates(rules_a: dict[str, Any]) -> None:
    rules_a["effective_from"] = "2025-01-01"
    rules_a["source"]["retrieved"] = "2026-11-29"
    assert parse_version(rules_a).effective_from == date(2025, 1, 1)


def test_placeholders_make_rules_incomplete(rules_a: dict[str, Any]) -> None:
    rules_a["regimes"][0]["blocks"][0]["energy_rate"] = "<TRANSCRIBE>"
    rules_a["levies"][0]["rate"] = "<VERIFY>"
    with pytest.raises(RulesIncomplete) as err:
        parse_version(rules_a)
    assert err.value.code == "RULES_INCOMPLETE"
    assert len(err.value.details["fields"]) == 2  # type: ignore[arg-type]


def test_find_placeholders_reports_root_string() -> None:
    assert find_placeholders("<TRANSCRIBE>") == ["<root>"]


@pytest.mark.parametrize(
    "value",
    [1.5, True, None, "abc", "-1", "NaN", "Infinity", [1]],
)
def test_money_rejects_bad_values(value: object) -> None:
    with pytest.raises(RulesInvalid):
        money(value, "x")


def test_money_accepts_int_and_string() -> None:
    assert str(money(5, "x")) == "5"
    assert str(money(" 4.10 ", "x")) == "4.10"


def _mutate(rules: dict[str, Any], path: list[Any], value: Any) -> None:
    node: Any = rules
    for key in path[:-1]:
        node = node[key]
    if value is _DELETE:
        del node[path[-1]]
    else:
        node[path[-1]] = value


_DELETE = object()

INVALID_CASES: list[tuple[str, list[Any], Any]] = [
    ("missing id", ["id"], _DELETE),
    ("blank category", ["category"], "  "),
    ("bad date", ["effective_from"], "01/01/2025"),
    ("numeric date", ["effective_from"], 20250101),
    ("to before from", ["effective_to"], date(2024, 1, 1)),
    ("base days zero", ["base_period_days"], 0),
    ("base days bool", ["base_period_days"], True),
    ("regimes empty", ["regimes"], []),
    ("regime not mapping", ["regimes", 0], "low"),
    ("applies_when not mapping", ["regimes", 0, "applies_when"], "max 60"),
    ("blocks empty", ["regimes", 0, "blocks"], []),
    ("block not mapping", ["regimes", 0, "blocks", 0], "0-30"),
    ("block gap", ["regimes", 0, "blocks", 1, "from"], 31),
    ("block to <= from", ["regimes", 0, "blocks", 0, "to"], 0),
    ("unbounded middle block", ["regimes", 1, "blocks", 2, "to"], None),
    ("float rate", ["regimes", 0, "blocks", 0, "energy_rate"], 5.0),
    ("low regime stops early", ["regimes", 0, "applies_when", "max_kwh"], 70),
    ("high regime bounded", ["regimes", 1, "blocks", 4, "to"], 500),
    ("regime gap", ["regimes", 1, "applies_when", "min_kwh_exclusive"], 70),
    ("levies not list", ["levies"], {"id": "SSCL"}),
    ("levy not mapping", ["levies", 0], "SSCL"),
    ("levy bad base", ["levies", 0, "base"], "total"),
    ("levy percent not fraction", ["levies", 0, "rate"], "2.5"),
    ("policies missing", ["policies"], _DELETE),
    ("bad policy", ["policies", "line_rounding"], "bankers"),
    ("verification not mapping", ["verification"], "verified"),
    ("bad status", ["verification", "status"], "approved"),
    ("unknown verified policy", ["verification", "policies_verified"], ["magic"]),
    ("source not mapping", ["source"], "PUCSL"),
    ("regime_flat without fixed", ["policies", "fixed_charge_rule"], "regime_flat"),
    ("advisories not list", ["advisories"], "LEVIES_UNVERIFIED"),
    ("advisory lowercase", ["advisories"], ["levies unverified"]),
]


@pytest.mark.parametrize(
    ("name", "path", "value"), INVALID_CASES, ids=[c[0] for c in INVALID_CASES]
)
def test_invalid_rules_are_rejected(
    rules_a: dict[str, Any], name: str, path: list[Any], value: Any
) -> None:
    _mutate(rules_a, path, value)
    with pytest.raises(RulesInvalid):
        parse_version(rules_a)


def test_rules_must_be_mapping() -> None:
    with pytest.raises(RulesInvalid):
        parse_version(["not", "a", "mapping"])  # type: ignore[arg-type]


def test_regimes_must_start_at_zero(rules_a: dict[str, Any]) -> None:
    rules_a["regimes"] = [rules_a["regimes"][1]]  # only the >60 regime
    with pytest.raises(RulesInvalid, match="start at 0"):
        parse_version(rules_a)


def test_only_highest_regime_may_be_unbounded(rules_a: dict[str, Any]) -> None:
    rules_a["regimes"][0]["applies_when"] = {}
    rules_a["regimes"][0]["blocks"][1]["to"] = None
    with pytest.raises(RulesInvalid):
        parse_version(rules_a)


def test_highest_regime_must_be_unbounded(rules_a: dict[str, Any]) -> None:
    rules_a["regimes"] = [rules_a["regimes"][0]]
    with pytest.raises(RulesInvalid, match="unbounded"):
        parse_version(rules_a)


def test_regime_flat_with_fixed_charges_loads(rules_a: dict[str, Any]) -> None:
    rules_a["policies"]["fixed_charge_rule"] = "regime_flat"
    rules_a["regimes"][0]["fixed_charge"] = "150.00"
    rules_a["regimes"][1]["fixed_charge"] = "900.00"
    version = parse_version(rules_a)
    assert str(version.regimes[1].fixed_charge) == "900.00"


def test_defaults_when_optional_sections_missing(rules_a: dict[str, Any]) -> None:
    for key in ("source", "verification", "levies"):
        del rules_a[key]
    version = parse_version(rules_a)
    assert version.status == "draft"
    assert version.levies == ()
    assert version.source.retrieved is None


def test_load_directory_reports_problems(tmp_path: Path) -> None:
    (tmp_path / "bad.yaml").write_text("id: [unclosed", encoding="utf-8")
    (tmp_path / "incomplete.yaml").write_text("id: X\nrate: '<TRANSCRIBE>'\n", encoding="utf-8")
    versions, problems = load_directory(tmp_path)
    assert versions == []
    assert sorted(p.code for p in problems) == ["RULES_INCOMPLETE", "RULES_INVALID"]


def test_repository_tariff_files_load_or_report_cleanly() -> None:
    """data/tariffs must never crash the loader; placeholders are reported, not used."""
    data_dir = Path(__file__).resolve().parents[3] / "data" / "tariffs"
    versions, problems = load_directory(data_dir)
    for version in versions:
        assert version.status in {"draft", "verified", "retired"}
    for problem in problems:
        assert problem.code in {"RULES_INCOMPLETE", "RULES_INVALID"}
