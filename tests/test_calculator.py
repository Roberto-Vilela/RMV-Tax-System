from decimal import Decimal

import pytest

from tax_engine.calculator import TaxReturnInput, compute
from tax_engine.config import SUPPORTED_YEARS


def test_all_years_supported():
    assert set(SUPPORTED_YEARS) >= {2021, 2022, 2023, 2024, 2025}


def test_standard_deduction_2023_single():
    res = compute(TaxReturnInput(year=2023, filing_status="single", wages=50000))
    assert res.standard_deduction == Decimal("13850")
    assert res.taxable_income == Decimal("36150")


def test_progressive_tax_2023_single():
    # taxable 36,150: 10% up to 11,000 + 12% of the rest
    res = compute(TaxReturnInput(year=2023, filing_status="single", wages=50000))
    expected = 11000 * 0.10 + (36150 - 11000) * 0.12
    assert res.tax_before_credits == Decimal(str(round(expected)))


def test_refund_when_overwithheld():
    res = compute(TaxReturnInput(
        year=2024, filing_status="single", wages=40000, federal_withheld=6000,
    ))
    assert res.refund > 0
    assert res.amount_owed == 0


def test_itemized_used_when_greater():
    res = compute(TaxReturnInput(
        year=2024, filing_status="single", wages=120000,
        use_itemized=True, state_local_taxes=10000, mortgage_interest=12000, charitable=3000,
    ))
    assert res.deduction_used == "itemized"
    # SALT capped at 10k + 12k + 3k = 25k > 14.6k standard
    assert res.itemized_deduction == Decimal("25000")
    assert res.deduction_amount == Decimal("25000")


def test_standard_used_when_greater():
    res = compute(TaxReturnInput(
        year=2024, filing_status="single", wages=120000,
        use_itemized=True, charitable=1000,
    ))
    assert res.deduction_used == "standard"


def test_adjustments_reduce_agi():
    res = compute(TaxReturnInput(year=2024, filing_status="single", wages=50000, adjustments=2500))
    assert res.agi == Decimal("47500")


def test_child_tax_credit_reduces_tax():
    base = compute(TaxReturnInput(year=2024, filing_status="married_jointly", wages=95000))
    with_kids = compute(TaxReturnInput(
        year=2024, filing_status="married_jointly", wages=95000, qualifying_children=2,
    ))
    assert with_kids.tax_after_credits < base.tax_after_credits
    assert with_kids.child_tax_credit == Decimal("4000")


def test_ctc_phaseout_high_income():
    res = compute(TaxReturnInput(
        year=2024, filing_status="married_jointly", wages=410000, qualifying_children=2,
    ))
    # AGI 410k, 10k over 400k -> 10 steps * $50 = $500 reduction from $4000
    assert res.child_tax_credit == Decimal("3500")


def test_invalid_status():
    import pytest
    with pytest.raises(ValueError):
        compute(TaxReturnInput(year=2023, filing_status="bogus", wages=1))


def test_unsupported_year():
    import pytest
    with pytest.raises(ValueError):
        compute(TaxReturnInput(year=1999, filing_status="single", wages=1))


def _sched_codes(inp):
    from tax_engine.forms import applicable_schedules
    return {s["code"] for s in applicable_schedules(inp, compute(inp))}


def test_schedule_b_triggered_over_1500():
    inp = TaxReturnInput(year=2024, filing_status="single", wages=50000, interest=1000, dividends=800)
    assert "Schedule B" in _sched_codes(inp)


def test_schedule_b_not_triggered_under_1500():
    inp = TaxReturnInput(year=2024, filing_status="single", wages=50000, interest=500)
    assert "Schedule B" not in _sched_codes(inp)


def test_schedule_a_when_itemized():
    inp = TaxReturnInput(year=2024, filing_status="single", wages=120000,
                         use_itemized=True, state_local_taxes=10000, mortgage_interest=12000)
    assert "Schedule A" in _sched_codes(inp)


def test_schedule_8812_with_children():
    inp = TaxReturnInput(year=2024, filing_status="single", wages=50000, qualifying_children=1)
    assert "Schedule 8812" in _sched_codes(inp)


def test_packet_contains_pages():
    from tax_engine.forms import render_packet
    inp = TaxReturnInput(year=2024, filing_status="married_jointly", wages=95000,
                         interest=1000, dividends=800, qualifying_children=2, adjustments=2000)
    html = render_packet(inp, taxpayer_name="TEST")
    assert "Form 1040" in html and "Schedule B" in html and "Schedule 8812" in html
    assert "Schedule 1" in html and "DRAFT" in html


def test_self_employment_tax_and_deduction():
    res = compute(TaxReturnInput(year=2024, filing_status="single", self_employment_profit=50000))
    net_earnings = Decimal("50000") * Decimal("0.9235")
    expected_se_tax = (net_earnings * Decimal("0.124") + net_earnings * Decimal("0.029")).quantize(Decimal("1"))
    assert res.self_employment_tax == expected_se_tax
    # half of SE tax reduces AGI below total income
    assert res.agi == res.total_income - (expected_se_tax / 2).quantize(Decimal("1"))
    assert "Schedule C" in _sched_codes(TaxReturnInput(year=2024, filing_status="single", self_employment_profit=50000))
    assert "Schedule SE" in _sched_codes(TaxReturnInput(year=2024, filing_status="single", self_employment_profit=50000))


def test_capital_gain_preferential_rate_low_income():
    # Taxable income entirely within the 0% LTCG bracket -> no tax
    res = compute(TaxReturnInput(year=2024, filing_status="single", capital_gain_long_term=20000))
    assert res.tax_before_credits == Decimal("0")


def test_capital_loss_limited_to_3000_with_carryover():
    res = compute(TaxReturnInput(year=2024, filing_status="single", wages=50000, capital_gain_long_term=-10000))
    assert res.capital_gain_taxable == Decimal("-3000")
    assert res.capital_loss_carryover == Decimal("7000")


def test_social_security_not_taxable_when_income_low():
    res = compute(TaxReturnInput(year=2024, filing_status="single", social_security_benefits=20000))
    assert res.taxable_social_security == Decimal("0")


def test_social_security_85_percent_taxable_high_income():
    res = compute(TaxReturnInput(year=2024, filing_status="single", wages=100000, social_security_benefits=20000))
    assert res.taxable_social_security == Decimal("17000")


def test_eitc_low_income_with_children():
    res = compute(TaxReturnInput(year=2024, filing_status="single", wages=20000, qualifying_children=2))
    assert res.earned_income_credit > 0
    assert "EIC Worksheet" in _sched_codes(TaxReturnInput(year=2024, filing_status="single", wages=20000, qualifying_children=2))


def test_eitc_not_available_for_married_separately():
    res = compute(TaxReturnInput(year=2024, filing_status="married_separately", wages=20000, qualifying_children=2))
    assert res.earned_income_credit == Decimal("0")


def test_education_credit_full_aotc():
    res = compute(TaxReturnInput(year=2024, filing_status="single", wages=40000, education_expenses=4000))
    assert res.education_credit_nonrefundable + res.education_credit_refundable == Decimal("2500")
    assert res.education_credit_refundable == Decimal("1000")  # 40% refundable


def test_savers_credit_applies_within_bracket_and_tax_limit():
    res = compute(TaxReturnInput(year=2024, filing_status="single", wages=35000, retirement_contributions=2000))
    assert res.saver_credit == Decimal("200")  # 10% bracket, not capped by tax liability


def test_savers_credit_capped_by_tax_liability():
    res = compute(TaxReturnInput(year=2024, filing_status="single", wages=20000, retirement_contributions=2000))
    assert res.saver_credit == res.tax_before_credits  # nonrefundable: capped, not the full 50%


def test_schedule_d_triggered_by_capital_gains():
    inp = TaxReturnInput(year=2024, filing_status="single", wages=50000, capital_gain_long_term=5000)
    assert "Schedule D" in _sched_codes(inp)


def test_total_tax_includes_se_tax_after_credits():
    res = compute(TaxReturnInput(year=2024, filing_status="single", wages=50000, self_employment_profit=30000))
    assert res.total_tax == res.tax_after_credits + res.self_employment_tax


def test_qualified_dividends_use_preferential_tax_treatment():
    ordinary = compute(TaxReturnInput(year=2024, filing_status="single", wages=40000, dividends=10000))
    qualified = compute(TaxReturnInput(
        year=2024, filing_status="single", wages=40000,
        dividends=10000, qualified_dividends=10000,
    ))
    assert qualified.tax_before_credits < ordinary.tax_before_credits
    assert qualified.lines["3a_qualified_dividends"] == Decimal("10000")


def test_qualified_dividends_cannot_exceed_total_dividends():
    with pytest.raises(ValueError, match="qualified_dividends"):
        compute(TaxReturnInput(year=2024, filing_status="single", dividends=100, qualified_dividends=101))


def test_actc_is_refundable_when_tax_is_zero():
    res = compute(TaxReturnInput(year=2024, filing_status="single", wages=5000, qualifying_children=1))
    assert res.child_tax_credit == Decimal("0")
    assert res.child_tax_credit_refundable == Decimal("375")
    assert res.refund >= Decimal("375")


def test_eitc_is_blocked_above_investment_income_limit():
    res = compute(TaxReturnInput(year=2024, filing_status="single", wages=20000, interest=11601))
    assert res.earned_income_credit == Decimal("0")


def test_self_employment_social_security_coordinates_with_w2_wages():
    res = compute(TaxReturnInput(year=2024, filing_status="single", wages=168600, self_employment_profit=50000))
    net_earnings = Decimal("50000") * Decimal("0.9235")
    assert res.self_employment_tax == (net_earnings * Decimal("0.029")).quantize(Decimal("1"))
