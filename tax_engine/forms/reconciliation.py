"""Consistency checks for the simulated Form 1040 packet."""
from __future__ import annotations

from decimal import Decimal


def reconcile_result(result) -> list[str]:
    lines = result.lines
    checks = {
        "line 9 total income": sum(lines[key] for key in (
            "1a_wages", "2b_interest", "3b_dividends", "4b_retirement_distributions",
            "6b_social_security_taxable", "7_capital_gain", "8_additional_income_schedule1",
        )),
        "line 11 AGI": max(Decimal("0"), lines["9_total_income"] - lines["10_adjustments"]),
        "line 15 taxable income": max(Decimal("0"), lines["11_agi"] - lines["12_deduction"]),
        "line 22 tax after credits": max(Decimal("0"), lines["16_tax"] - lines["19_ctc"] - lines["20_schedule3_nonrefundable_credits"]),
        "line 24 total tax": lines["22_tax_after_credits"] + lines["23_other_taxes_schedule2_se_tax"],
        "line 33 total payments": sum(lines[key] for key in (
            "25_withholding", "26_estimated", "27_eitc", "28_actc", "31_schedule3_refundable_credits",
        )),
        "line 34 refund": max(Decimal("0"), lines["33_total_payments"] - lines["24_total_tax"]),
        "line 37 amount owed": max(Decimal("0"), lines["24_total_tax"] - lines["33_total_payments"]),
    }
    actual = {
        "line 9 total income": lines["9_total_income"], "line 11 AGI": lines["11_agi"],
        "line 15 taxable income": lines["15_taxable_income"], "line 22 tax after credits": lines["22_tax_after_credits"],
        "line 24 total tax": lines["24_total_tax"], "line 33 total payments": lines["33_total_payments"],
        "line 34 refund": lines["34_refund"], "line 37 amount owed": lines["37_amount_owed"],
    }
    return [f"{name}: expected {expected}, got {actual[name]}" for name, expected in checks.items()
            if expected != actual[name]]


def assert_reconciled(result) -> None:
    errors = reconcile_result(result)
    if errors:
        raise ValueError("Form 1040/schedule reconciliation failed: " + "; ".join(errors))
