"""Write validated numeric values into official IRS XFA datasets."""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path
import re

import pikepdf

from .official_field_maps import form1040_field_map
from .official_schedule_maps import DRAW_MAPS, SCHEDULE_CODES

VALIDATED_SCHEDULE_YEARS = {2024}


def _value(value) -> str:
    amount = Decimal(str(value))
    if amount == amount.to_integral_value():
        return str(int(amount))
    return format(amount, "f")


def _set_dataset_node(raw: bytes, node: str, value: str) -> bytes:
    tag = re.escape(node)
    pattern = re.compile(rb"<" + tag.encode() + rb"(?:\s[^>]*)?\s*/>")
    replacement = f"<{node}>{value}</{node}>".encode()
    raw, count = pattern.subn(replacement, raw, count=1)
    if count != 1:
        raise ValueError(f"XFA dataset node not found or already populated: {node}")
    return raw


def fill_form1040(year: int, values: dict[str, object], output: str | Path,
                  root: str | Path = ".", template: str | Path | None = None) -> Path:
    """Create an official-template copy with numeric Form 1040 datasets filled.

    This writes the XFA data packet only. It does not submit, sign, flatten, or
    guarantee visual rendering in every PDF viewer; those remain release gates.
    """
    root = Path(root)
    source = Path(template) if template else root / "data" / "official_forms" / str(year) / "f1040.pdf"
    destination = Path(output)
    field_map = form1040_field_map(year, root)
    unknown = sorted(set(values) - set(field_map))
    if unknown:
        raise ValueError(f"Unsupported Form 1040 value keys: {unknown}")
    with pikepdf.Pdf.open(source) as pdf:
        xfa = pdf.Root["/AcroForm"]["/XFA"]
        datasets = next(xfa[i + 1] for i in range(0, len(xfa), 2) if str(xfa[i]) == "datasets")
        raw = datasets.read_bytes()
        for logical, amount in values.items():
            raw = _set_dataset_node(raw, field_map[logical], _value(amount))
        datasets.write(raw)
        pdf.save(destination)
    return destination


def fill_schedule(schedule: str, year: int, values: dict[str, object], output: str | Path,
                  root: str | Path = ".", template: str | Path | None = None) -> Path:
    if schedule not in SCHEDULE_CODES:
        raise ValueError(f"Unsupported official schedule: {schedule}")
    if year not in VALIDATED_SCHEDULE_YEARS:
        raise ValueError(f"Official {schedule} writer is not visually validated for tax year {year}")
    root = Path(root)
    code = SCHEDULE_CODES[schedule]
    source = Path(template) if template else root / "data" / "official_forms" / str(year) / f"{code}.pdf"
    inventory_path = source.with_suffix(".fields.json")
    fields = __import__("json").loads(inventory_path.read_text())["fields"]
    by_name = {item["name"]: item["bind_ref"] for item in fields if item.get("bind_ref")}
    draw_map = DRAW_MAPS[schedule]
    unknown = sorted(set(values) - set(draw_map))
    if unknown:
        raise ValueError(f"Unsupported {schedule} value keys: {unknown}")
    missing = sorted(name for name in set(draw_map.values()) if name not in by_name)
    if missing:
        raise ValueError(f"{schedule} {year} map references missing XFA fields: {missing}")
    with pikepdf.Pdf.open(source) as pdf:
        xfa = pdf.Root["/AcroForm"]["/XFA"]
        datasets = next(xfa[i + 1] for i in range(0, len(xfa), 2) if str(xfa[i]) == "datasets")
        raw = datasets.read_bytes()
        for logical, amount in values.items():
            raw = _set_dataset_node(raw, by_name[draw_map[logical]], _value(amount))
        datasets.write(raw)
        pdf.save(output)
    return Path(output)
