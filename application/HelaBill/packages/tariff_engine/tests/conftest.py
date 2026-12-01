from __future__ import annotations

import copy
from pathlib import Path
from typing import Any

import pytest
import yaml

from tariff_engine import TariffBook, load_directory

FIXTURES = Path(__file__).parent / "fixtures" / "tariffs"
GOLDEN = Path(__file__).resolve().parents[3] / "eval" / "golden" / "tariff_cases.yaml"


@pytest.fixture(scope="session")
def book() -> TariffBook:
    versions, problems = load_directory(FIXTURES)
    assert not problems
    return TariffBook(versions)


@pytest.fixture
def rules_a() -> dict[str, Any]:
    """A fresh, mutable copy of fixture A's rule set."""
    data = yaml.safe_load((FIXTURES / "TEST-DOMESTIC-A.yaml").read_text(encoding="utf-8"))
    return copy.deepcopy(data)
