"""HelaBill tariff engine: the only component that produces money values (§2, §6)."""

from .engine import ENGINE_VERSION, TariffBook, calculate, units_from_readings
from .errors import (
    InvalidInput,
    NoTariffForDate,
    RulesIncomplete,
    RulesInvalid,
    TariffEngineError,
    UnknownCategory,
)
from .loader import LoadProblem, load_directory, load_file, parse_version, rules_sha256
from .models import CalculationInput, CalculationResult, LineItem, TariffVersion

__all__ = [
    "ENGINE_VERSION",
    "CalculationInput",
    "CalculationResult",
    "InvalidInput",
    "LineItem",
    "LoadProblem",
    "NoTariffForDate",
    "RulesIncomplete",
    "RulesInvalid",
    "TariffBook",
    "TariffEngineError",
    "TariffVersion",
    "UnknownCategory",
    "calculate",
    "load_directory",
    "load_file",
    "parse_version",
    "rules_sha256",
    "units_from_readings",
]
