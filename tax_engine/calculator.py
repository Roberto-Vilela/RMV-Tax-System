"""Core 1040 calculation engine (prototype, federal only).

Covers: wages/interest/dividends/unemployment, capital gains (preferential rate),
self-employment income + SE tax, retirement distributions, Social Security
taxability, standard/itemized deduction, Child Tax Credit, EITC, education
credit (AOTC-style), and the Retirement Savings Contributions (Saver's) Credit.

Money is handled with Decimal and rounded to whole dollars, matching how the
IRS Form 1040 is completed. This is a SIMULATION, not tax advice. Several
credits (EITC, education credit, Saver's Credit) use simplified formulas
instead of the IRS's literal $50-increment lookup tables — see each helper's
docstring and `tax_engine/years/*.json` for the documented approximations.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal

from .config import load_year

FILING_STATUSES = {
    "single",
    "married_jointly",
    "married_separately",
    "head_of_household",
    "qualifying_widow",
}

MARRIED_STATUSES = {"married_jointly", "married_separately", "qualifying_widow"}


def _d(value) -> Decimal:
    return Decimal(str(value))


def _dollars(value: Decimal) -> Decimal:
    return value.quantize(Decimal("1"), rounding=ROUND_HALF_UP)


@dataclass
class TaxReturnInput:
    year: int
    filing_status: str
    # income
    wages: float = 0.0            # W-2 box 1
    interest: float = 0.0         # 1099-INT
    dividends: float = 0.0        # 1099-DIV (ordinary)
    qualified_dividends: float = 0.0  # 1099-DIV box 1b, included in dividends
    unemployment: float = 0.0     # 1099-G
    capital_gain_short_term: float = 0.0   # Schedule D short-term net gain/loss
    capital_gain_long_term: float = 0.0    # Schedule D long-term net gain/loss (preferential rate)
    self_employment_profit: float = 0.0    # Schedule C net profit (revenue - expenses)
    retirement_distributions: float = 0.0  # 1099-R taxable amount (simplified: fully taxable)
    social_security_benefits: float = 0.0  # SSA-1099 gross benefits
    tax_exempt_interest: float = 0.0       # municipal bond interest, used only for SS taxability worksheet
    # above-the-line adjustments (Schedule 1) -> reduce AGI (excludes SE tax deduction, computed automatically)
    adjustments: float = 0.0      # e.g. student loan interest, HSA, IRA
    # withholding / payments
    federal_withheld: float = 0.0
    estimated_payments: float = 0.0
    # dependents / status
    qualifying_children: int = 0  # under 17, for CTC and EITC
    other_dependents: int = 0
    taxpayer_65_or_blind: int = 0  # count of applicable boxes (0-2)
    spouse_65_or_blind: int = 0
    # itemized deductions (Schedule A) -- if provided, greater of std/itemized is used
    use_itemized: bool = False
    medical_expenses: float = 0.0     # deductible portion computed vs 7.5% AGI floor
    state_local_taxes: float = 0.0    # SALT (capped at 10,000)
    mortgage_interest: float = 0.0
    charitable: float = 0.0
    # credits
    education_expenses: float = 0.0     # qualified tuition/fees for the education credit (AOTC-style)
    retirement_contributions: float = 0.0  # elective deferrals/IRA contributions for the Saver's Credit

    def validate(self) -> None:
        for name in _MONEY_FIELDS:
            setattr(self, name, _normalize_money(getattr(self, name)))
        for name in _NON_NEGATIVE_MONEY_FIELDS:
            if getattr(self, name) < 0:
                raise ValueError(f"{name} cannot be negative")
        for name in ("qualifying_children", "other_dependents", "taxpayer_65_or_blind", "spouse_65_or_blind"):
            value = int(getattr(self, name))
            if value < 0 or value > 20:
                raise ValueError(f"{name} must be between 0 and 20")
            setattr(self, name, value)
        if self.filing_status not in FILING_STATUSES:
            raise ValueError(
                f"Invalid filing_status '{self.filing_status}'. "
                f"Expected one of {sorted(FILING_STATUSES)}"
            )
        if self.qualified_dividends > self.dividends:
            raise ValueError("qualified_dividends cannot exceed dividends")


@dataclass
class TaxReturnResult:
    year: int
    filing_status: str
    total_income: Decimal
    agi: Decimal
    standard_deduction: Decimal
    itemized_deduction: Decimal
    deduction_used: str
    deduction_amount: Decimal
    taxable_income: Decimal
    tax_before_credits: Decimal
    child_tax_credit: Decimal
    child_tax_credit_refundable: Decimal
    saver_credit: Decimal
    education_credit_nonrefundable: Decimal
    education_credit_refundable: Decimal
    tax_after_credits: Decimal
    self_employment_tax: Decimal
    total_tax: Decimal
    earned_income_credit: Decimal
    taxable_social_security: Decimal
    capital_gain_taxable: Decimal
    capital_loss_carryover: Decimal
    qualified_dividends: Decimal
    total_payments: Decimal
    refund: Decimal
    amount_owed: Decimal
    lines: dict = field(default_factory=dict)


_MONEY_FIELDS = (
    "wages", "interest", "dividends", "qualified_dividends", "unemployment",
    "capital_gain_short_term", "capital_gain_long_term", "self_employment_profit",
    "retirement_distributions", "social_security_benefits", "tax_exempt_interest",
    "adjustments", "federal_withheld", "estimated_payments", "medical_expenses",
    "state_local_taxes", "mortgage_interest", "charitable", "education_expenses",
    "retirement_contributions",
)
_NON_NEGATIVE_MONEY_FIELDS = tuple(name for name in _MONEY_FIELDS if name not in {
    "capital_gain_short_term", "capital_gain_long_term", "self_employment_profit"
})


def _normalize_money(value) -> Decimal:
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError("Money values must be finite")
    return result


def _bracket_tax(taxable: Decimal, brackets: list) -> Decimal:
    """Progressive tax using (threshold, rate) pairs sorted ascending."""
    tax = Decimal("0")
    for i, (threshold, rate) in enumerate(brackets):
        low = _d(threshold)
        if taxable <= low:
            break
        high = _d(brackets[i + 1][0]) if i + 1 < len(brackets) else None
        upper = taxable if high is None else min(taxable, high)
        tax += (upper - low) * _d(rate)
    return tax


def _stacked_bracket_tax(base: Decimal, amount: Decimal, brackets: list) -> Decimal:
    """Tax on `amount` of income stacked on top of `base` (used for the preferential
    capital-gains rate, which applies based on where the gain falls once stacked on
    top of ordinary taxable income — the IRS "Qualified Dividends and Capital Gain
    Tax Worksheet" method, simplified to a single 0/15/20% bracket table)."""
    if amount <= 0:
        return Decimal("0")
    top = base + amount
    tax = Decimal("0")
    for i, (threshold, rate) in enumerate(brackets):
        low = _d(threshold)
        high = _d(brackets[i + 1][0]) if i + 1 < len(brackets) else None
        seg_low = max(low, base)
        seg_high = top if high is None else min(top, high)
        if seg_high > seg_low:
            tax += (seg_high - seg_low) * _d(rate)
    return tax


def _standard_deduction(cfg: dict, inp: TaxReturnInput) -> Decimal:
    base = _d(cfg["standard_deduction"][inp.filing_status])
    add = cfg.get("additional_standard_deduction", {})
    married = inp.filing_status in {"married_jointly", "married_separately", "qualifying_widow"}
    per_box = _d(add.get("aged_or_blind_married" if married else "aged_or_blind_single", 0))
    boxes = inp.taxpayer_65_or_blind + (inp.spouse_65_or_blind if married else 0)
    return base + per_box * boxes


SALT_CAP = Decimal("10000")
MEDICAL_AGI_FLOOR = Decimal("0.075")
CAPITAL_LOSS_LIMIT = Decimal("-3000")


def itemized_deduction_detail(inp: TaxReturnInput, agi: Decimal) -> dict:
    """Line-level breakdown of the itemized deduction (Schedule A), shared by the
    calculator and the Schedule A renderer so the two never drift apart."""
    medical_floor = agi * MEDICAL_AGI_FLOOR
    medical = max(Decimal("0"), _d(inp.medical_expenses) - medical_floor)
    salt = min(_d(inp.state_local_taxes), SALT_CAP)
    mortgage = _d(inp.mortgage_interest)
    charitable = _d(inp.charitable)
    return {
        "medical_expenses": _d(inp.medical_expenses),
        "medical_floor": medical_floor,
        "medical_deductible": medical,
        "salt": salt,
        "mortgage_interest": mortgage,
        "charitable": charitable,
        "total": medical + salt + mortgage + charitable,
    }


def _itemized_deduction(inp: TaxReturnInput, agi: Decimal) -> Decimal:
    return itemized_deduction_detail(inp, agi)["total"]


def child_tax_credit_detail(cfg: dict, inp: TaxReturnInput, agi: Decimal,
                            earned_income: Decimal) -> dict:
    """Return nonrefundable CTC/ODC and the year-versioned ACTC estimate.

    Eligibility facts not collected by this worksheet (SSN, residency and
    support) remain outside the calculation and must be reviewed separately.
    """
    ctc = cfg["child_tax_credit"]
    child_tentative = _d(ctc["per_child"]) * inp.qualifying_children
    odc_tentative = _d(ctc["other_dependent"]) * inp.other_dependents
    start = _d(ctc["phaseout_start"].get(inp.filing_status, ctc["phaseout_start"]["default"]))
    if agi > start:
        over = agi - start
        steps = (over / Decimal("1000")).to_integral_value(rounding="ROUND_CEILING")
        reduction = steps * Decimal("50")
        child_tentative = max(Decimal("0"), child_tentative - reduction)
        odc_tentative = max(Decimal("0"), odc_tentative - reduction)
    earned_base = max(Decimal("0"), earned_income - _d(ctc.get("actc_earned_income_threshold", 2500)))
    actc_earned_limit = earned_base * _d(ctc.get("actc_earned_income_rate", 0.15))
    return {
        "child": child_tentative,
        "odc": odc_tentative,
        "total": child_tentative + odc_tentative,
        "actc_limit": min(
            child_tentative,
            _d(ctc.get("actc_per_child", 0)) * inp.qualifying_children,
            actc_earned_limit,
        ),
    }


def self_employment_tax_detail(cfg: dict, inp: TaxReturnInput) -> dict:
    """Schedule SE: SE tax and the above-the-line deduction for half of it."""
    se_cfg = cfg["self_employment_tax"]
    profit = _d(inp.self_employment_profit)
    net_earnings = max(Decimal("0"), profit) * _d(se_cfg["net_earnings_factor"])
    wage_base = _d(se_cfg["ss_wage_base"])
    remaining_ss_base = max(Decimal("0"), wage_base - _d(inp.wages))
    ss_portion = min(net_earnings, remaining_ss_base) * _d(se_cfg["ss_rate"])
    medicare_portion = net_earnings * _d(se_cfg["medicare_rate"])
    se_tax = ss_portion + medicare_portion
    return {
        "net_profit": profit,
        "net_earnings": net_earnings,
        "se_tax": se_tax,
        "deduction": se_tax / 2,
    }


def capital_gain_detail(inp: TaxReturnInput) -> dict:
    """Net capital gain/loss (Schedule D), with the $3,000 annual capital-loss
    limit against ordinary income and carryover of any excess loss."""
    st = _d(inp.capital_gain_short_term)
    lt = _d(inp.capital_gain_long_term)
    net = st + lt
    if net < CAPITAL_LOSS_LIMIT:
        allowed = CAPITAL_LOSS_LIMIT
        carryover = -(net - CAPITAL_LOSS_LIMIT)
    else:
        allowed = net
        carryover = Decimal("0")
    # Only the long-term portion of a net gain gets the preferential rate.
    preferential = max(Decimal("0"), min(lt, allowed)) if allowed > 0 else Decimal("0")
    return {"short_term": st, "long_term": lt, "allowed": allowed,
            "carryover": carryover, "preferential": preferential,
            "qualified_dividends": _d(inp.qualified_dividends)}


def social_security_taxability(cfg: dict, inp: TaxReturnInput, other_income: Decimal) -> Decimal:
    """Taxable portion of Social Security benefits (SSA worksheet, simplified)."""
    benefits = _d(inp.social_security_benefits)
    if benefits <= 0:
        return Decimal("0")
    thresholds = cfg["social_security_taxability_thresholds"][inp.filing_status]
    t1, t2 = _d(thresholds[0]), _d(thresholds[1])
    provisional = other_income + _d(inp.tax_exempt_interest) + benefits / 2
    if provisional <= t1:
        return Decimal("0")
    if provisional <= t2:
        return min(benefits * Decimal("0.5"), (provisional - t1) * Decimal("0.5"))
    tier2 = min((provisional - t2) * Decimal("0.85") + min(benefits, t2 - t1) * Decimal("0.5"),
                benefits * Decimal("0.85"))
    return max(Decimal("0"), tier2)


def earned_income_credit(cfg: dict, inp: TaxReturnInput, earned_income: Decimal, agi: Decimal) -> Decimal:
    """Simplified EITC formula (rate * earned income, capped, phased out by the
    greater of earned income or AGI). Does not model the literal $50-increment
    IRS EIC table, investment-income limit, or age/residency tests."""
    if inp.filing_status == "married_separately":
        return Decimal("0")
    eitc = cfg["eitc"]
    investment_income = (
        _d(inp.interest) + _d(inp.tax_exempt_interest) + _d(inp.dividends)
        + max(Decimal("0"), capital_gain_detail(inp)["allowed"])
    )
    if investment_income > _d(eitc.get("investment_income_limit", "Infinity")):
        return Decimal("0")
    key = "3plus" if inp.qualifying_children >= 3 else str(inp.qualifying_children)
    if earned_income <= 0:
        return Decimal("0")
    rate = _d(eitc["rate"][key])
    max_credit = _d(eitc["max_credit"][key])
    tentative = min(earned_income * rate, max_credit)
    phaseout_start = _d(eitc["phaseout_start_single"][key])
    if inp.filing_status == "married_jointly":
        phaseout_start += _d(eitc["married_jointly_phaseout_add"])
    phaseout_rate = _d(eitc["phaseout_rate"][key])
    basis = max(earned_income, agi)
    if basis > phaseout_start:
        tentative -= (basis - phaseout_start) * phaseout_rate
    return max(Decimal("0"), tentative)


def education_credit_detail(cfg: dict, inp: TaxReturnInput, agi: Decimal) -> dict:
    """Simplified American Opportunity Tax Credit: 100% of the first $2,000 of
    qualified expenses + 25% of the next $2,000, phased out by MAGI (approximated
    with AGI), 40% refundable. MFS is not eligible for education credits."""
    edu = cfg["education_credit"]
    if inp.filing_status == "married_separately":
        return {"tentative": Decimal("0"), "nonrefundable": Decimal("0"), "refundable": Decimal("0")}
    expenses = _d(inp.education_expenses)
    full = _d(edu["aotc_full_amount"])
    second = _d(edu["aotc_second_amount"])
    tentative = min(expenses, full) + max(Decimal("0"), min(expenses, full + second) - full) * _d(edu["aotc_second_rate"])
    tentative = min(tentative, _d(edu["aotc_max_credit"]))

    married = inp.filing_status in MARRIED_STATUSES
    start = _d(edu["phaseout_start_married"] if married else edu["phaseout_start_single"])
    end = _d(edu["phaseout_end_married"] if married else edu["phaseout_end_single"])
    if tentative > 0 and agi > start:
        span = max(end - start, Decimal("1"))
        reduction_ratio = min(Decimal("1"), (agi - start) / span)
        tentative = tentative * (Decimal("1") - reduction_ratio)
    tentative = max(Decimal("0"), tentative)
    refundable = tentative * _d(edu["aotc_refundable_rate"])
    return {"tentative": tentative, "nonrefundable": tentative - refundable, "refundable": refundable}


def saver_credit_amount(cfg: dict, inp: TaxReturnInput, agi: Decimal) -> Decimal:
    """Retirement Savings Contributions (Saver's) Credit — nonrefundable."""
    sc = cfg["saver_credit"]
    if inp.filing_status == "head_of_household":
        brackets = sc["brackets_head_of_household"]
    elif inp.filing_status in {"married_jointly", "qualifying_widow"}:
        brackets = sc["brackets_married_jointly"]
    else:
        brackets = sc["brackets_single"]
    contribution = min(_d(inp.retirement_contributions), _d(sc["max_contribution"]))
    if contribution <= 0:
        return Decimal("0")
    for threshold, rate in brackets:
        if agi <= _d(threshold):
            return contribution * _d(rate)
    return Decimal("0")


def compute(inp: TaxReturnInput) -> TaxReturnResult:
    inp.validate()
    cfg = load_year(inp.year)

    se = self_employment_tax_detail(cfg, inp)
    cap_gain = capital_gain_detail(inp)

    other_income = (
        _d(inp.wages) + _d(inp.interest) + _d(inp.dividends) + _d(inp.unemployment)
        + cap_gain["allowed"] + se["net_profit"] + _d(inp.retirement_distributions)
        - _d(inp.adjustments) - se["deduction"]
    )
    taxable_ss = social_security_taxability(cfg, inp, other_income)

    total_income = _dollars(
        _d(inp.wages) + _d(inp.interest) + _d(inp.dividends) + _d(inp.unemployment)
        + cap_gain["allowed"] + se["net_profit"] + _d(inp.retirement_distributions) + taxable_ss
    )
    adjustments_total = _dollars(_d(inp.adjustments) + se["deduction"])
    agi = max(Decimal("0"), total_income - adjustments_total)

    std = _dollars(_standard_deduction(cfg, inp))
    itemized = _dollars(_itemized_deduction(inp, agi))
    if inp.use_itemized and itemized >= std:
        deduction_used, deduction = "itemized", itemized
    else:
        deduction_used, deduction = "standard", std
    taxable = max(Decimal("0"), agi - deduction)

    preferential = min(cap_gain["preferential"] + cap_gain["qualified_dividends"], taxable)
    ordinary_taxable = taxable - preferential
    brackets = cfg["brackets"][inp.filing_status]
    tax_ordinary = _bracket_tax(ordinary_taxable, brackets)
    tax_cg = _stacked_bracket_tax(ordinary_taxable, preferential, cfg["capital_gains_brackets"][inp.filing_status])
    tax_before = _dollars(tax_ordinary + tax_cg)

    saver_tentative = saver_credit_amount(cfg, inp, agi)
    edu = education_credit_detail(cfg, inp, agi)
    earned_income_for_credits = _d(inp.wages) + max(Decimal("0"), se["net_earnings"])
    ctc_detail = child_tax_credit_detail(cfg, inp, agi, earned_income_for_credits)

    remaining = tax_before
    ctc = _dollars(min(ctc_detail["total"], remaining)); remaining -= ctc
    saver = _dollars(min(saver_tentative, remaining)); remaining -= saver
    edu_nonref = _dollars(min(edu["nonrefundable"], remaining)); remaining -= edu_nonref
    tax_after = max(Decimal("0"), remaining)
    child_nonref = min(ctc_detail["child"], ctc)
    actc = _dollars(min(ctc_detail["actc_limit"], max(Decimal("0"), ctc_detail["child"] - child_nonref)))

    se_tax = _dollars(se["se_tax"])
    total_tax = tax_after + se_tax

    earned_income = earned_income_for_credits
    eitc = _dollars(earned_income_credit(cfg, inp, earned_income, agi))
    edu_refundable = _dollars(edu["refundable"])

    payments = _dollars(_d(inp.federal_withheld) + _d(inp.estimated_payments)) + eitc + edu_refundable + actc
    refund = max(Decimal("0"), payments - total_tax)
    owed = max(Decimal("0"), total_tax - payments)

    return TaxReturnResult(
        year=inp.year,
        filing_status=inp.filing_status,
        total_income=total_income,
        agi=agi,
        standard_deduction=std,
        itemized_deduction=itemized,
        deduction_used=deduction_used,
        deduction_amount=deduction,
        taxable_income=taxable,
        tax_before_credits=tax_before,
        child_tax_credit=ctc,
        child_tax_credit_refundable=actc,
        saver_credit=saver,
        education_credit_nonrefundable=edu_nonref,
        education_credit_refundable=edu_refundable,
        tax_after_credits=tax_after,
        self_employment_tax=se_tax,
        total_tax=_dollars(total_tax),
        earned_income_credit=eitc,
        taxable_social_security=_dollars(taxable_ss),
        capital_gain_taxable=_dollars(cap_gain["allowed"]),
        capital_loss_carryover=_dollars(cap_gain["carryover"]),
        qualified_dividends=_dollars(_d(inp.qualified_dividends)),
        total_payments=payments,
        refund=refund,
        amount_owed=owed,
        lines={
            "1a_wages": _dollars(_d(inp.wages)),
            "3a_qualified_dividends": _dollars(_d(inp.qualified_dividends)),
            "2b_interest": _dollars(_d(inp.interest)),
            "3b_dividends": _dollars(_d(inp.dividends)),
            "4b_retirement_distributions": _dollars(_d(inp.retirement_distributions)),
            "6b_social_security_taxable": _dollars(taxable_ss),
            "7_capital_gain": _dollars(cap_gain["allowed"]),
            "8_additional_income_schedule1": _dollars(_d(inp.unemployment) + se["net_profit"]),
            "9_total_income": total_income,
            "10_adjustments": adjustments_total,
            "11_agi": agi,
            "12_deduction": deduction,
            "15_taxable_income": taxable,
            "16_tax": tax_before,
            "19_ctc": ctc,
            "28_actc": actc,
            "20_schedule3_nonrefundable_credits": saver + edu_nonref,
            "22_tax_after_credits": tax_after,
            "23_other_taxes_schedule2_se_tax": se_tax,
            "24_total_tax": _dollars(total_tax),
            "25_withholding": _dollars(_d(inp.federal_withheld)),
            "26_estimated": _dollars(_d(inp.estimated_payments)),
            "27_eitc": eitc,
            "31_schedule3_refundable_credits": edu_refundable,
            "33_total_payments": payments,
            "34_refund": refund,
            "37_amount_owed": owed,
        },
    )
