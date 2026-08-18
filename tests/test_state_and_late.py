from datetime import date
from decimal import Decimal

import pytest

from app.models import TaxReturnData
from tax_engine.calculator import TaxReturnInput
from tax_engine.late_returns import estimate_past_due
from tax_engine.states.massachusetts import calculate_massachusetts
from tax_engine.validation import validate_return


def test_massachusetts_simple_w2_resident_form1_worksheet():
    result = calculate_massachusetts(
        TaxReturnInput(year=2024, filing_status="single", wages=50000),
        withholding=Decimal("3000"),
    )
    assert result.massachusetts_income == Decimal("45600")
    assert result.tax == Decimal("2280")
    assert result.refund == Decimal("720")


def test_massachusetts_blocks_nonresident_until_form_1_nr_py_exists():
    with pytest.raises(ValueError, match="Form 1-NR/PY"):
        calculate_massachusetts(
            TaxReturnInput(year=2024, filing_status="single", wages=50000),
            residency="nonresident",
        )


def test_massachusetts_w2_slice_rejects_non_w2_income():
    with pytest.raises(ValueError, match="interest"):
        calculate_massachusetts(
            TaxReturnInput(year=2024, filing_status="single", wages=50000, interest=1)
        )


def test_past_due_estimate_is_zero_when_no_balance():
    result = estimate_past_due(
        tax_year=2024, tax_due=Decimal("0"),
        filing_date=date(2026, 8, 18), payment_date=date(2026, 8, 18), federal=True,
    )
    assert result["is_past_due"] is True
    assert result["total_with_penalties_interest"] == Decimal("0")


def test_api_contract_accepts_ma_and_late_context():
    data = TaxReturnData(
        year=2024, filing_status="single", wages=50000,
        state="MA", ma_residency="resident", ma_withheld=2500,
        return_filing_date=date(2026, 8, 18),
    )
    assert data.state == "MA"
    assert data.return_filing_date == date(2026, 8, 18)


def test_pre_print_validation_flags_past_due_and_missing_payments():
    from tax_engine.calculator import compute
    data = TaxReturnData(year=2024, filing_status="single", wages=50000,
                         return_filing_date=date(2026, 8, 18))
    result = validate_return(payload=data, federal=compute(TaxReturnInput(year=2024, filing_status="single", wages=50000)))
    assert result["ready_to_print"] is True
    codes = {item["code"] for item in result["warnings"]}
    assert {"PAST_DUE", "NO_FEDERAL_PAYMENTS"} <= codes
