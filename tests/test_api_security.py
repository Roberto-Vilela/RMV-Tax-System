from decimal import Decimal

import pytest

from app import db
from app.models import SaveReturnRequest, TaxReturnData


def payload(**overrides):
    value = {
        "year": 2024,
        "filing_status": "single",
        "taxpayer_name": "TEST TAXPAYER",
        "wages": "50000.00",
        "federal_withheld": "6000.00",
    }
    value.update(overrides)
    return value


def test_money_is_validated_as_decimal_and_negative_income_is_rejected():
    with pytest.raises(ValueError):
        TaxReturnData(**payload(wages="not-a-number"))
    with pytest.raises(ValueError):
        TaxReturnData(**payload(wages=-1))


def test_unknown_fields_are_rejected():
    with pytest.raises(ValueError):
        TaxReturnData(**payload(unknown_field=1))


def test_returns_are_isolated_by_workspace_owner(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "returns.db")
    db.init_db()
    data = TaxReturnData(**payload()).model_dump(mode="json")
    return_id = db.save_return("Private return", data, {"refund": 1, "amount_owed": 0}, "owner-a")

    assert len(db.list_returns("owner-a")) == 1
    assert db.list_returns("owner-b") == []
    assert db.get_return(return_id, "owner-b") is None
    assert db.delete_return(return_id, "owner-b") is False
    assert db.get_return(return_id, "owner-a") is not None


def test_saved_payload_uses_json_decimal_values(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", tmp_path / "returns.db")
    db.init_db()
    request = SaveReturnRequest(label="Decimal return", data=TaxReturnData(**payload(wages="123.45")))
    return_id = db.save_return(request.label, request.data.model_dump(mode="json"), {"refund": 1}, "owner-a")
    result = db.get_return(return_id, "owner-a")
    assert Decimal(result["payload"]["wages"]) == Decimal("123.45")
