"""Typed errors raised by the tariff engine (§6 step 1).

The engine never returns zero as a fallback; every failure is one of these.
Each error carries a stable ``code`` that the API maps to its error body.
"""

from __future__ import annotations


class TariffEngineError(Exception):
    """Base class for all engine errors."""

    code = "TARIFF_ENGINE_ERROR"

    def __init__(self, message: str, **details: object) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class InvalidInput(TariffEngineError):
    """The calculation input is impossible (negative units, bad dates, ...)."""

    code = "INVALID_INPUT"


class UnknownCategory(InvalidInput):
    """No tariff versions exist for the requested category."""

    code = "UNKNOWN_CATEGORY"


class NoTariffForDate(TariffEngineError):
    """No usable tariff version covers (part of) the billing period."""

    code = "NO_TARIFF_FOR_DATE"


class RulesInvalid(TariffEngineError):
    """A tariff rule set failed schema validation."""

    code = "RULES_INVALID"


class RulesIncomplete(RulesInvalid):
    """A tariff rule set still contains <TRANSCRIBE>/<VERIFY> placeholders."""

    code = "RULES_INCOMPLETE"
