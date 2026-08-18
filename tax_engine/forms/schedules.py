"""Generate the applicable IRS schedules as simulated DRAFT pages.

Which schedules appear is decided automatically from the taxpayer's data, mirroring
the real filing rules (simplified for this prototype)."""
from __future__ import annotations

from decimal import Decimal

from ..calculator import (
    TaxReturnInput,
    capital_gain_detail,
    compute,
    education_credit_detail,
    itemized_deduction_detail,
    saver_credit_amount,
    self_employment_tax_detail,
)
from ..config import load_year
from . import _shell as S

SCHEDULE_B_THRESHOLD = Decimal("1500")


def _d(v) -> Decimal:
    return Decimal(str(v))


def applicable_schedules(inp: TaxReturnInput, res) -> list[dict]:
    """Return metadata for each schedule that this return requires."""
    out: list[dict] = []
    if inp.adjustments > 0 or inp.unemployment > 0 or inp.self_employment_profit != 0:
        out.append({"code": "Schedule 1", "title": "Additional Income and Adjustments to Income"})
    if _d(inp.interest) + _d(inp.dividends) > SCHEDULE_B_THRESHOLD:
        out.append({"code": "Schedule B", "title": "Interest and Ordinary Dividends"})
    if res.deduction_used == "itemized":
        out.append({"code": "Schedule A", "title": "Itemized Deductions"})
    if inp.capital_gain_short_term != 0 or inp.capital_gain_long_term != 0:
        out.append({"code": "Schedule D", "title": "Capital Gains and Losses"})
    if inp.self_employment_profit != 0:
        out.append({"code": "Schedule C", "title": "Profit or Loss From Business"})
        out.append({"code": "Schedule SE", "title": "Self-Employment Tax"})
        out.append({"code": "Schedule 2", "title": "Additional Taxes"})
    if inp.qualifying_children > 0 or inp.other_dependents > 0:
        out.append({"code": "Schedule 8812", "title": "Credits for Qualifying Children and Other Dependents"})
    if res.saver_credit > 0 or res.education_credit_nonrefundable > 0 or res.education_credit_refundable > 0:
        out.append({"code": "Schedule 3", "title": "Additional Credits and Payments"})
    if res.earned_income_credit > 0:
        out.append({"code": "EIC Worksheet", "title": "Earned Income Credit Worksheet"})
    if inp.education_expenses > 0:
        out.append({"code": "Form 8863", "title": "Education Credits"})
    return out


def _schedule_1(inp: TaxReturnInput, res, name, ssn) -> str:
    rows = (
        S.line_row("3", "Business income (Schedule C)", max(Decimal("0"), _d(inp.self_employment_profit)))
        + S.line_row("7", "Unemployment compensation", res.lines["8_additional_income_schedule1"] - max(Decimal("0"), _d(inp.self_employment_profit)))
        + S.line_row("10", "Total additional income", res.lines["8_additional_income_schedule1"], strong=True)
        + S.line_row("15", "Deductible part of self-employment tax", self_employment_tax_detail(load_year(inp.year), inp)["deduction"])
        + S.line_row("25", "Total adjustments to income", res.lines["10_adjustments"], strong=True)
    )
    return S.page("Schedule 1", "Additional Income and Adjustments to Income", res.year, name, ssn, rows,
                  footer="Line 10 flows to Form 1040 line 8; line 25 flows to Form 1040 line 10.")


def _schedule_b(inp: TaxReturnInput, res, name, ssn) -> str:
    rows = (
        S.line_row("2", "Total taxable interest", res.lines["2b_interest"], strong=True)
        + S.line_row("6", "Total ordinary dividends", res.lines["3b_dividends"], strong=True)
    )
    return S.page("Schedule B", "Interest and Ordinary Dividends", res.year, name, ssn, rows,
                  footer="Required because interest + dividends exceed $1,500. Line 2 → 1040 2b; line 6 → 1040 3b.")


def _schedule_a(inp: TaxReturnInput, res, name, ssn) -> str:
    detail = itemized_deduction_detail(inp, res.agi)
    rows = (
        S.line_row("1", "Medical/dental expenses", detail["medical_expenses"])
        + S.line_row("3", "AGI x 7.5% (floor)", detail["medical_floor"])
        + S.line_row("4", "Deductible medical", detail["medical_deductible"])
        + S.line_row("5e", "State/local taxes (capped at $10,000)", detail["salt"])
        + S.line_row("8e", "Home mortgage interest", detail["mortgage_interest"])
        + S.line_row("11", "Gifts to charity", detail["charitable"])
        + S.line_row("17", "Total itemized deductions", res.itemized_deduction, strong=True)
    )
    return S.page("Schedule A", "Itemized Deductions", res.year, name, ssn, rows,
                  footer="Line 17 flows to Form 1040 line 12 (used because it exceeds the standard deduction).")


def _schedule_d(inp: TaxReturnInput, res, name, ssn) -> str:
    detail = capital_gain_detail(inp)
    rows = (
        S.line_row("1b", "Net short-term capital gain/loss", detail["short_term"])
        + S.line_row("8b", "Net long-term capital gain/loss", detail["long_term"])
        + S.line_row("16", "Net capital gain/loss", detail["short_term"] + detail["long_term"], strong=True)
        + S.line_row("21", "Allowable loss (limited to $3,000)", detail["allowed"])
        + S.line_row("cf", "Capital loss carryover to next year", detail["carryover"])
    )
    return S.page("Schedule D", "Capital Gains and Losses", res.year, name, ssn, rows,
                  footer="Line 16/21 flows to Form 1040 line 7. Long-term gains taxed at preferential rates "
                         "(0/15/20%) via the Qualified Dividends and Capital Gain Tax Worksheet (simplified).")


def _schedule_c(inp: TaxReturnInput, res, name, ssn) -> str:
    profit = _d(inp.self_employment_profit)
    rows = (
        S.line_row("31", "Net profit or (loss)", profit, strong=True)
    )
    return S.page("Schedule C", "Profit or Loss From Business", res.year, name, ssn, rows,
                  footer="Net profit entered directly (revenue/expense detail not itemized in this prototype). "
                         "Line 31 flows to Schedule 1, line 3 and to Schedule SE.")


def _schedule_se(inp: TaxReturnInput, res, name, ssn) -> str:
    se = self_employment_tax_detail(load_year(inp.year), inp)
    rows = (
        S.line_row("2", "Net profit from Schedule C", se["net_profit"])
        + S.line_row("4a", "Net earnings from self-employment (x 92.35%)", se["net_earnings"])
        + S.line_row("12", "Self-employment tax", se["se_tax"], strong=True)
        + S.line_row("13", "Deduction for one-half of SE tax", se["deduction"])
    )
    return S.page("Schedule SE", "Self-Employment Tax", res.year, name, ssn, rows,
                  footer="Line 12 flows to Schedule 2 (other taxes) and into Form 1040 total tax. "
                         "Line 13 flows to Schedule 1 line 15 (adjustment to income).")


def _schedule_2(inp: TaxReturnInput, res, name, ssn) -> str:
    rows = S.line_row("4", "Self-employment tax (Schedule SE)", res.self_employment_tax, strong=True)
    return S.page("Schedule 2", "Additional Taxes", res.year, name, ssn, rows,
                  footer="Line 4 flows to Form 1040 line 23.")


def _schedule_8812(inp: TaxReturnInput, res, name, ssn) -> str:
    rows = (
        S.line_row("4", "Number of qualifying children under 17", inp.qualifying_children)
        + S.line_row("6", "Number of other dependents", inp.other_dependents)
        + S.line_row("14", "Child tax credit / credit for other dependents", res.child_tax_credit, strong=True)
        + S.line_row("27", "Additional child tax credit", res.child_tax_credit_refundable, strong=True)
    )
    return S.page("Schedule 8812", "Credits for Qualifying Children and Other Dependents", res.year,
                  name, ssn, rows, footer="Line 14 flows to Form 1040 line 19; line 27 flows to Form 1040 line 28.")


def _schedule_3(inp: TaxReturnInput, res, name, ssn) -> str:
    edu = education_credit_detail(load_year(inp.year), inp, res.agi)
    rows = (
        S.line_row("3", "Education credits (nonrefundable portion)", edu["nonrefundable"])
        + S.line_row("4", "Retirement savings contributions (Saver's) credit", res.saver_credit)
        + S.line_row("8", "Total other nonrefundable credits", res.saver_credit + edu["nonrefundable"], strong=True)
        + S.line_row("13c", "Refundable education credit (Form 8863, line 8)", edu["refundable"])
    )
    return S.page("Schedule 3", "Additional Credits and Payments", res.year, name, ssn, rows,
                  footer="Line 8 flows to Form 1040 line 20. Line 13c flows to Form 1040 line 31.")


def _eic_worksheet(inp: TaxReturnInput, res, name, ssn) -> str:
    se = self_employment_tax_detail(load_year(inp.year), inp)
    rows = (
        S.line_row("1", "Earned income (wages + net SE earnings)",
                    _d(inp.wages) + max(Decimal("0"), se["net_earnings"]))
        + S.line_row("2", "Number of qualifying children (capped at 3 for the credit table)",
                      min(inp.qualifying_children, 3))
        + S.line_row("3", "Earned Income Credit", res.earned_income_credit, strong=True)
    )
    return S.page("EIC Worksheet", "Earned Income Credit Worksheet", res.year, name, ssn, rows,
                  footer="Simplified formula, not the literal IRS EIC lookup table (see tax_engine/years/*.json). "
                         "Line 3 flows to Form 1040 line 27 as a refundable credit/payment.")


def _form_8863(inp: TaxReturnInput, res, name, ssn) -> str:
    edu = education_credit_detail(load_year(inp.year), inp, res.agi)
    rows = (
        S.line_row("1", "Qualified education expenses", inp.education_expenses)
        + S.line_row("8", "Tentative American Opportunity Credit", edu["tentative"])
        + S.line_row("19", "Nonrefundable education credit", edu["nonrefundable"], strong=True)
        + S.line_row("8", "Refundable education credit", edu["refundable"], strong=True)
    )
    return S.page("Form 8863", "Education Credits (Simulated Worksheet)", res.year, name, ssn, rows,
                  footer="Nonrefundable amount flows to Schedule 3 line 3; refundable amount flows to Schedule 3 line 13c.")


_RENDERERS = {
    "Schedule 1": _schedule_1,
    "Schedule B": _schedule_b,
    "Schedule A": _schedule_a,
    "Schedule D": _schedule_d,
    "Schedule C": _schedule_c,
    "Schedule SE": _schedule_se,
    "Schedule 2": _schedule_2,
    "Schedule 8812": _schedule_8812,
    "Schedule 3": _schedule_3,
    "EIC Worksheet": _eic_worksheet,
    "Form 8863": _form_8863,
}


def render_schedule_pages(inp: TaxReturnInput, res, name: str, ssn: str) -> str:
    return "".join(
        _RENDERERS[s["code"]](inp, res, name, ssn)
        for s in applicable_schedules(inp, res)
    )
