"""Inventory of official IRS templates used by the manual-filing workflow.

This catalog deliberately distinguishes a downloaded IRS template from a form
that has a validated field/coordinate map. A template is never treated as
production-ready merely because its PDF exists.
"""
from __future__ import annotations

import json
from pathlib import Path

SUPPORTED_YEARS = (2021, 2022, 2023, 2024, 2025)
OFFICIAL_FORMS = (
    ("Form 1040", "f1040"),
    ("Schedule 1", "f1040s1"),
    ("Schedule 2", "f1040s2"),
    ("Schedule 3", "f1040s3"),
    ("Schedule A", "f1040sa"),
    ("Schedule B", "f1040sb"),
    ("Schedule C", "f1040sc"),
    ("Schedule D", "f1040sd"),
    ("Schedule SE", "f1040sse"),
    ("Schedule 8812", "f1040s8812"),
    ("Form 8863", "f8863"),
)


def catalog(root: str | Path = ".") -> list[dict]:
    root = Path(root)
    result = []
    for year in SUPPORTED_YEARS:
        for title, code in OFFICIAL_FORMS:
            pdf = root / "data" / "official_forms" / str(year) / f"{code}.pdf"
            inventory = pdf.with_suffix(".fields.json")
            field_count = None
            if inventory.exists():
                field_count = json.loads(inventory.read_text()).get("field_count")
            result.append({
                "year": year,
                "title": title,
                "code": code,
                "template_path": str(pdf) if pdf.exists() else None,
                "template_status": ("inventory_ready" if inventory.exists() else "downloaded_unmapped") if pdf.exists() else "missing",
                "official_format": "XFA" if pdf.exists() else None,
                "field_inventory_count": field_count,
                "production_ready": False,
            })
    return result
