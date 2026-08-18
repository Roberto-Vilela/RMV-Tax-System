"""Extract field-like XFA draw nodes from the official IRS PDFs.

This is an inventory, not a production field map. Coordinates are preserved
for later review because XFA node names and layout can change by tax year.
Requires the qpdf command-line utility.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path


DRAW_RE = re.compile(r'<draw\s+name="([^"]+)"(?P<attrs>[^>]*)>(?P<body>.*?)</draw\s*>', re.S)


def _attr(attrs: str, name: str) -> str | None:
    match = re.search(rf'\b{name}="([^"]+)"', attrs)
    return match.group(1) if match else None


def extract(pdf: Path) -> dict:
    with tempfile.NamedTemporaryFile(suffix=".pdf") as tmp:
        subprocess.run(
            ["qpdf", "--qdf", "--object-streams=disable", str(pdf), tmp.name],
            check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
        )
        raw = Path(tmp.name).read_text(errors="ignore")
    fields = []
    for index, match in enumerate(DRAW_RE.finditer(raw)):
        attrs = match.group("attrs")
        binding = re.search(r'<traverse\s+ref="([^"]+)', match.group("body"))
        fields.append({
            "index": index,
            "name": match.group(1),
            "x": _attr(attrs, "x"),
            "y": _attr(attrs, "y"),
            "width": _attr(attrs, "w"),
            "height": _attr(attrs, "h"),
            "bind_ref": binding.group(1).removesuffix("[0]") if binding else None,
        })
    return {"source": str(pdf), "format": "XFA", "field_count": len(fields), "fields": fields}


def main(root: Path) -> int:
    for pdf in sorted((root / "data" / "official_forms").glob("*/*.pdf")):
        output = pdf.with_suffix(".fields.json")
        inventory = extract(pdf)
        output.write_text(json.dumps(inventory, indent=2) + "\n")
        print(f"{pdf}: {inventory['field_count']} fields")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Path(sys.argv[1] if len(sys.argv) > 1 else ".")))
