import os

from app.main import ReturnPayload, official_form1040_preview


def test_official_form1040_endpoint_returns_valid_pdf():
    response = official_form1040_preview(ReturnPayload(**{
        "year": 2024, "filing_status": "single", "wages": 40000,
        "dividends": 10000, "qualified_dividends": 10000,
    }))
    assert response.media_type == "application/pdf"
    assert response.path.read_bytes().startswith(b"%PDF")
    os.unlink(response.path)
