from decimal import Decimal

import pytest

from tax_engine.calculator import TaxReturnInput, compute
from tax_engine.forms.form1040 import render_packet
from tax_engine.forms.reconciliation import assert_reconciled, reconcile_result
from tax_engine.forms.schedules import applicable_schedules


def test_normal_result_reconciles_and_packet_has_trace_columns():
    inp = TaxReturnInput(year=2024, filing_status="single", wages=5000, qualifying_children=1)
    result = compute(inp)
    assert reconcile_result(result) == []
    html = render_packet(inp, taxpayer_name="Test Taxpayer")
    assert 'Form 1040' in html
    assert 'Additional child tax credit' in html
    assert 'Source document / taxpayer entry' in html


def test_schedules_follow_input_and_include_missing_phase5_forms():
    inp = TaxReturnInput(year=2024, filing_status="single", self_employment_profit=10000,
                         education_expenses=2000)
    codes = [item["code"] for item in applicable_schedules(inp, compute(inp))]
    assert {"Schedule C", "Schedule SE", "Schedule 2", "Form 8863"}.issubset(codes)
    html = render_packet(inp)
    assert 'Additional Taxes' in html
    assert 'Education Credits (Simulated Worksheet)' in html


def test_reconciliation_blocks_tampered_payment_total():
    result = compute(TaxReturnInput(year=2024, filing_status="single", wages=40000))
    result.lines["33_total_payments"] += Decimal("1")
    with pytest.raises(ValueError, match="reconciliation failed"):
        assert_reconciled(result)
