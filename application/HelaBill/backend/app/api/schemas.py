"""Request bodies (Pydantic v2). Money/units arrive as decimal strings (§4)."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Annotated, Literal

from pydantic import BaseModel, BeforeValidator, ConfigDict, EmailStr, Field, field_validator


def _strict_decimal(value: object) -> object:
    """Accept decimal strings and ints; reject floats so no binary rounding sneaks in."""
    if isinstance(value, (bool, float)):
        raise ValueError('send numbers as decimal strings, e.g. "145.50"')
    if isinstance(value, str):
        try:
            parsed = Decimal(value.strip().replace(",", ""))
        except InvalidOperation as exc:
            raise ValueError("not a decimal number") from exc
        if not parsed.is_finite():
            raise ValueError("not a finite number")
        return parsed
    return value


DecimalStr = Annotated[Decimal, BeforeValidator(_strict_decimal)]
Units = Annotated[DecimalStr, Field(ge=0, le=100000, decimal_places=2)]
Money = Annotated[DecimalStr, Field(ge=-10_000_000, le=10_000_000, decimal_places=2)]
Language = Literal["en", "si", "ta"]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class DevRegister(Strict):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    display_name: str | None = Field(default=None, max_length=80)
    preferred_language: Language = "en"


class DevLogin(Strict):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class ProfileUpdate(Strict):
    display_name: str | None = Field(default=None, max_length=80)
    preferred_language: Language | None = None


class DeleteAccount(Strict):
    confirm: Literal["DELETE"]


class PremisesCreate(Strict):
    nickname: str = Field(min_length=1, max_length=60)
    utility: Literal["CEB", "LECO"] = "CEB"
    account_ref: str | None = Field(default=None, max_length=40)

    @field_validator("account_ref")
    @classmethod
    def _digits(cls, value: str | None) -> str | None:
        if value is None:
            return None
        digits = "".join(ch for ch in value if ch.isdigit())
        if len(digits) < 4:
            raise ValueError("account number must contain at least 4 digits")
        return digits


class PeriodFields(Strict):
    period_start: date
    period_end: date
    units_kwh: Units | None = None
    prev_reading: int | None = Field(default=None, ge=0, le=99_999_999)
    curr_reading: int | None = Field(default=None, ge=0, le=99_999_999)
    meter_digits: int | None = Field(default=None, ge=3, le=8)


class CalculatorRequest(PeriodFields):
    category: str = Field(default="DOMESTIC", max_length=40)


class BillCreate(PeriodFields):
    premises_id: uuid.UUID | None = None
    printed_total: Money | None = None
    due_date: date | None = None
    tariff_category: str = Field(default="DOMESTIC", max_length=40)


class BillUpdate(Strict):
    period_start: date | None = None
    period_end: date | None = None
    units_kwh: Units | None = None
    prev_reading: int | None = Field(default=None, ge=0, le=99_999_999)
    curr_reading: int | None = Field(default=None, ge=0, le=99_999_999)
    meter_digits: int | None = Field(default=None, ge=3, le=8)
    printed_total: Money | None = None
    due_date: date | None = None
    tariff_category: str | None = Field(default=None, max_length=40)


class ExtractionPatch(Strict):
    fields: dict[str, str | None]


class ConfirmDocument(Strict):
    premises_id: uuid.UUID | None = None


class ConversationCreate(Strict):
    language: Language = "en"


class MessageContext(Strict):
    bill_id: uuid.UUID | None = None


class MessageCreate(Strict):
    content: str = Field(min_length=1, max_length=2000)
    context: MessageContext | None = None


class VerifyTariff(Strict):
    verified_by: str = Field(min_length=2, max_length=80)
