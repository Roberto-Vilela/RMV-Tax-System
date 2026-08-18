"""Prototype demo: compute a return and generate a simulated 1040 copy.

Usage:
    python demo.py                # runs a sample for each supported year
    python demo.py 2023           # one year, opens HTML at output/1040_2023.html
"""
import sys
from pathlib import Path

from tax_engine.calculator import TaxReturnInput, compute
from tax_engine.config import SUPPORTED_YEARS
from tax_engine.forms import render_html, render_packet

OUT = Path(__file__).parent / "output"
OUT.mkdir(exist_ok=True)


def sample(year: int) -> None:
    inp = TaxReturnInput(
        year=year,
        filing_status="married_jointly",
        wages=95000,
        interest=450,
        dividends=1200,
        federal_withheld=11000,
        qualifying_children=2,
    )
    res = compute(inp)
    html = render_html(res, taxpayer_name="ROBERTO & SAMPLE VILELA")
    path = OUT / f"1040_{year}.html"
    path.write_text(html, encoding="utf-8")
    packet = render_packet(inp, taxpayer_name="ROBERTO & SAMPLE VILELA")
    (OUT / f"packet_{year}.html").write_text(packet, encoding="utf-8")
    result = f"refund ${res.refund:,.0f}" if res.refund > 0 else f"owe ${res.amount_owed:,.0f}"
    print(f"[{year}] taxable=${res.taxable_income:,.0f} tax=${res.tax_after_credits:,.0f} "
          f"-> {result}  ->  {path}")


if __name__ == "__main__":
    years = [int(sys.argv[1])] if len(sys.argv) > 1 else SUPPORTED_YEARS
    for y in years:
        sample(y)
