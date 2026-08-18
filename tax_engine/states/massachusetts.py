"""Massachusetts Form 1 worksheet for the supported simple resident case.

This is deliberately a separate calculation from federal Form 1040.  The first
supported state slice is a full-year MA resident with W-2 wages only.  The
official Form 1/1-NR-PY workbooks, Schedule HC and other MA additions,
subtractions and credits require additional facts and are rejected until their
year-specific rules are implemented and tested.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP

from tax_engine.calculator import TaxReturnInput


SUPPORTED_MA_YEARS = {2021, 2022, 2023, 2024, 2025}
MA_RATE = Decimal("0.05")
PERSONAL_EXEMPTION = {
    "single": Decimal("4400"),
    "married_jointly": Decimal("8800"),
    "married_separately": Decimal("4400"),
    "head_of_household": Decimal("6800"),
    "qualifying_widow": Decimal("8800"),
}


def _dollars(value: Decimal) -> Decimal:
    return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class MassachusettsResult:
    state: str
    residency: str
    gross_income: Decimal
    massachusetts_income: Decimal
    personal_exemption: Decimal
    tax: Decimal
    withholding: Decimal
    refund: Decimal
    amount_owed: Decimal
    supported: bool
    warnings: tuple[str, ...] = ()


def calculate_massachusetts(inp: TaxReturnInput, *, residency: str = "resident",
                            withholding: Decimal = Decimal("0")) -> MassachusettsResult:
    if inp.year not in SUPPORTED_MA_YEARS:
        raise ValueError(f"Massachusetts tax year {inp.year} is not supported")
    if residency != "resident":
        raise ValueError("MA part-year and nonresident returns require Form 1-NR/PY and are not yet supported")

    unsupported = {
        "interest": inp.interest, "dividends": inp.dividends,
        "unemployment": inp.unemployment,
        "capital_gain_short_term": inp.capital_gain_short_term,
        "capital_gain_long_term": inp.capital_gain_long_term,
        "self_employment_profit": inp.self_employment_profit,
        "retirement_distributions": inp.retirement_distributions,
        "social_security_benefits": inp.social_security_benefits,
        "adjustments": inp.adjustments,
        "education_expenses": inp.education_expenses,
    }
    present = [name for name, value in unsupported.items() if Decimal(str(value)) != 0]
    if present:
        raise ValueError("MA W-2-only worksheet cannot process: " + ", ".join(present))

    gross = _dollars(Decimal(str(inp.wages)))
    exemption = PERSONAL_EXEMPTION[inp.filing_status]
    ma_income = max(Decimal("0"), gross - exemption)
    tax = _dollars(ma_income * MA_RATE)
    withheld = _dollars(Decimal(str(withholding)))
    refund = max(Decimal("0"), withheld - tax)
    owed = max(Decimal("0"), tax - withheld)
    warnings = (
        "MA Form 1 resident W-2-only worksheet; verify Form W-2 and Form 1 instructions.",
        "MA health-care Schedule HC, exemptions, credits and non-wage income require additional facts.",
    )
    return MassachusettsResult("MA", residency, gross, ma_income, exemption, tax,
                               withheld, refund, owed, True, warnings)
