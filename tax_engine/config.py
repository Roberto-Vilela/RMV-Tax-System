"""Load year-versioned tax parameters from tax_engine/years/*.json."""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

YEARS_DIR = Path(__file__).parent / "years"

SUPPORTED_YEARS = sorted(
    int(p.stem) for p in YEARS_DIR.glob("*.json")
)


@lru_cache(maxsize=None)
def load_year(year: int) -> dict:
    """Return the parameter dict for a given tax year."""
    path = YEARS_DIR / f"{year}.json"
    if not path.exists():
        raise ValueError(
            f"Tax year {year} not supported. Available: {SUPPORTED_YEARS}"
        )
    return json.loads(path.read_text(encoding="utf-8"))
