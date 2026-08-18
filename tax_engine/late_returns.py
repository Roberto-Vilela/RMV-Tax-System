"""Past-due return estimates.

Penalties and interest are estimates for planning the paper filing package. The
IRS/DOR notice, payment date, extensions, abatements and current rate tables
control the final assessment.
"""
from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP
import calendar


def _dollars(value: Decimal) -> Decimal:
    return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


def _months_late(start: date, end: date) -> int:
    if end <= start:
        return 0
    months = (end.year - start.year) * 12 + end.month - start.month
    if end.day > start.day:
        months += 1
    return max(1, months)


def estimate_past_due(*, tax_year: int, tax_due: Decimal, filing_date: date | None,
                      payment_date: date | None, federal: bool) -> dict:
    """Estimate filing/payment penalties and daily-compounded interest.

    The rate is a conservative configurable planning rate by tax year. It is
    exposed in the result so a tax professional can replace it with the exact
    quarterly IRS/DOR rate before finalizing a return.
    """
    due = date(tax_year + 1, 4, 15)
    end = filing_date or date.today()
    payment_end = payment_date or end
    balance = max(Decimal("0"), Decimal(str(tax_due)))
    filing_months = _months_late(due, end)
    payment_months = _months_late(due, payment_end)
    filing_penalty = min(balance * Decimal("0.05") * filing_months, balance * Decimal("0.25")) if federal else min(balance * Decimal("0.01") * filing_months, balance * Decimal("0.25"))
    payment_penalty = min(balance * Decimal("0.005") * payment_months, balance * Decimal("0.25")) if federal else min(balance * Decimal("0.01") * payment_months, balance * Decimal("0.25"))
    # Rate tables belong in a maintained release artifact; these defaults are
    # estimates only and are not presented as an IRS/DOR assessment.
    annual_rate = {2021: Decimal("0.03"), 2022: Decimal("0.05"), 2023: Decimal("0.07"), 2024: Decimal("0.08"), 2025: Decimal("0.07")}.get(tax_year, Decimal("0.08"))
    if not federal:
        annual_rate += Decimal("0.04")
    days = max(0, (payment_end - due).days)
    interest = balance * ((Decimal("1") + annual_rate / Decimal("365")) ** days - Decimal("1")) if days else Decimal("0")
    return {
        "tax_year": tax_year, "is_past_due": end > due, "due_date": due.isoformat(),
        "as_of": end.isoformat(), "months_late": filing_months,
        "tax_due_before_penalties": _dollars(balance),
        "filing_penalty_estimate": _dollars(filing_penalty) if balance else Decimal("0"),
        "payment_penalty_estimate": _dollars(payment_penalty) if balance else Decimal("0"),
        "interest_rate_estimate": annual_rate, "interest_estimate": _dollars(interest) if balance else Decimal("0"),
        "total_with_penalties_interest": _dollars(balance + filing_penalty + payment_penalty + interest),
        "estimate_only": True,
        "warning": "Estimate only; confirm exact rate, extension, notice, abatement and payment history with IRS/DOR.",
    }
