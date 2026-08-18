"""Validated-name stage of the official Form 1040 XFA map.

The map names are checked against the downloaded inventory. It only describes
field identity; writing values into XFA and visual validation remain separate
release gates.
"""
from __future__ import annotations

from pathlib import Path
import json


def form1040_field_map(year: int, root: str | Path = ".") -> dict[str, str]:
    if year not in range(2021, 2026):
        raise ValueError(f"Unsupported Form 1040 template year: {year}")
    income = {
        "1a_wages": "Ln1" if year == 2021 else "Ln1a",
        "2b_interest": "Ln2b", "3a_qualified_dividends": "Ln3a",
        "3b_dividends": "Ln3b", "4b_retirement_distributions": "Ln4b",
        "6b_social_security_taxable": "Ln6b",
    }
    totals = {
        "7_capital_gain": "Ln7a" if year == 2025 else "Ln7",
        "8_additional_income_schedule1": "Ln8", "9_total_income": "Ln9",
        "10_adjustments": "Ln10", "11_agi": "Ln11a" if year == 2025 else "Ln11",
        "12_deduction": "Ln12c" if year in (2021, 2022) else ("Ln12e" if year == 2025 else "Ln12"),
        "15_taxable_income": "Ln15", "16_tax": "Ln16", "19_ctc": "Ln19",
        "20_schedule3_nonrefundable_credits": "Ln20", "22_tax_after_credits": "Ln22",
        "23_other_taxes_schedule2_se_tax": "Ln23", "24_total_tax": "Ln24",
        "25_withholding": "Ln25d", "26_estimated": "Ln26",
        "27_eitc": "Ln27a" if year in (2021, 2025) else "Ln27", "28_actc": "Ln28",
        "31_schedule3_refundable_credits": "Ln31", "33_total_payments": "Ln33",
        "34_refund": "Ln34", "37_amount_owed": "Ln37",
    }
    if year in (2022, 2023, 2024):
        totals["37_amount_owed"] = "R10"
    draw_mapping = income | totals
    inventory_path = Path(root) / "data" / "official_forms" / str(year) / "f1040.fields.json"
    fields = json.loads(inventory_path.read_text())["fields"]
    by_name = {}
    for item in fields:
        if item.get("bind_ref"):
            by_name.setdefault(item["name"], item["bind_ref"])
    missing = sorted(name for name in set(draw_mapping.values()) if name not in by_name)
    if missing:
        raise ValueError(f"Form 1040 {year} map references missing XFA fields: {missing}")
    return {key: by_name[name] for key, name in draw_mapping.items()}
