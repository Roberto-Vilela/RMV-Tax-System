"""Canonical, validated API models for a federal worksheet return."""
from __future__ import annotations

from decimal import Decimal
from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from tax_engine.config import SUPPORTED_YEARS

FilingStatus = Literal[
    "single",
    "married_jointly",
    "married_separately",
    "head_of_household",
    "qualifying_widow",
]
StateCode = Literal["none", "MA"]
MAResidency = Literal["resident", "part_year", "nonresident"]
Money = Annotated[Decimal, Field(ge=Decimal("0"), le=Decimal("1000000000"))]
SignedMoney = Annotated[Decimal, Field(ge=Decimal("-1000000000"), le=Decimal("1000000000"))]
Count = Annotated[int, Field(ge=0, le=20)]


class TaxReturnData(BaseModel):
    """Single canonical declaration payload shared by API, storage and engine."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    year: int
    filing_status: FilingStatus
    taxpayer_name: str = Field(default="SAMPLE TAXPAYER", min_length=1, max_length=200)

    # State and filing context are intentionally separate from the federal facts.
    # A state return shares source income, but it has its own rules and form.
    state: StateCode = "none"
    ma_residency: MAResidency = "resident"
    ma_withheld: Money = Decimal("0")
    return_filing_date: date | None = None
    tax_payment_date: date | None = None

    wages: Money = Decimal("0")
    interest: Money = Decimal("0")
    dividends: Money = Decimal("0")
    qualified_dividends: Money = Decimal("0")
    unemployment: Money = Decimal("0")
    capital_gain_short_term: SignedMoney = Decimal("0")
    capital_gain_long_term: SignedMoney = Decimal("0")
    self_employment_profit: SignedMoney = Decimal("0")
    retirement_distributions: Money = Decimal("0")
    social_security_benefits: Money = Decimal("0")
    tax_exempt_interest: Money = Decimal("0")
    adjustments: Money = Decimal("0")
    federal_withheld: Money = Decimal("0")
    estimated_payments: Money = Decimal("0")

    qualifying_children: Count = 0
    other_dependents: Count = 0
    taxpayer_65_or_blind: Count = 0
    spouse_65_or_blind: Count = 0

    use_itemized: bool = False
    medical_expenses: Money = Decimal("0")
    state_local_taxes: Money = Decimal("0")
    mortgage_interest: Money = Decimal("0")
    charitable: Money = Decimal("0")
    education_expenses: Money = Decimal("0")
    retirement_contributions: Money = Decimal("0")

    @field_validator("year")
    @classmethod
    def supported_year(cls, value: int) -> int:
        if value not in SUPPORTED_YEARS:
            raise ValueError(f"Unsupported tax year: {value}")
        return value

    @field_validator("taxpayer_name")
    @classmethod
    def non_blank_name(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("taxpayer_name cannot be blank")
        return value.strip()

    @field_validator("return_filing_date", "tax_payment_date")
    @classmethod
    def dates_are_reasonable(cls, value: date | None) -> date | None:
        if value and value.year < 2000:
            raise ValueError("filing and payment dates must be after 2000")
        return value


class SaveReturnRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    label: str = Field(default="My return", min_length=1, max_length=120)
    data: TaxReturnData

    @field_validator("label")
    @classmethod
    def non_blank_label(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("label cannot be blank")
        return value.strip()
