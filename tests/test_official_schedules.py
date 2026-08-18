import pikepdf

import pytest

from tax_engine.forms.official_xfa import fill_schedule


def test_schedule_b_xfa_dataset_can_be_filled(tmp_path):
    output = tmp_path / "schedule-b.pdf"
    fill_schedule("Schedule B", 2024, {"interest": 2000, "dividends": 3000}, output)
    with pikepdf.Pdf.open(output) as pdf:
        xfa = pdf.Root["/AcroForm"]["/XFA"]
        datasets = next(xfa[i + 1] for i in range(0, len(xfa), 2) if str(xfa[i]) == "datasets")
        raw = datasets.read_bytes()
        assert b">2000</" in raw and b">3000</" in raw


def test_schedule_se_and_8812_maps_exist_for_2024(tmp_path):
    for schedule, values in (
        ("Schedule SE", {"net_profit": 10000, "net_earnings": 9235, "se_tax": 1305, "deduction": 652}),
        ("Schedule 8812", {"qualifying_children": 1, "other_dependents": 0, "ctc": 0, "actc": 1700}),
    ):
        fill_schedule(schedule, 2024, values, tmp_path / f"{schedule}.pdf")


def test_remaining_schedule_maps_exist_for_2024(tmp_path):
    cases = {
        "Schedule 1": {"business": 10000, "unemployment": 0, "total_additional": 10000, "se_deduction": 650, "adjustments": 650},
        "Schedule 3": {"education_nonrefundable": 1500, "saver_credit": 0, "total_nonrefundable": 1500, "education_refundable": 1000},
        "Schedule A": {"medical_expenses": 10000, "medical_floor": 3000, "medical_deductible": 7000, "salt": 5000, "mortgage_interest": 4000, "charitable": 1000, "total_itemized": 17000},
        "Schedule D": {"short_term": 1000, "long_term": 2000, "net_gain": 3000, "allowed_loss": 0},
        "Form 8863": {"education_expenses": 3000, "refundable": 1000, "nonrefundable": 1500},
    }
    for schedule, values in cases.items():
        fill_schedule(schedule, 2024, values, tmp_path / f"{schedule}.pdf")


def test_schedule_writer_blocks_unvalidated_year(tmp_path):
    with pytest.raises(ValueError, match="not visually validated"):
        fill_schedule("Schedule B", 2023, {"interest": 1, "dividends": 1}, tmp_path / "schedule-b.pdf")
