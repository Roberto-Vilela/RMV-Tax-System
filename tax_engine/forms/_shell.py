"""Shared rendering primitives for the simulated tax packet (1040 + schedules).

Everything produced here is a DRAFT / WORKSHEET meant to be copied onto the
official IRS forms. It is watermarked and must not be filed as-is.
"""
from __future__ import annotations

from decimal import Decimal
from html import escape


def money(v) -> str:
    return f"{Decimal(str(v)):,.0f}"


def line_row(line: str, label: str, value, strong: bool = False, source: str = "", rule: str = "") -> str:
    cls = "strong" if strong else ""
    if not source:
        source = "W-2 / taxpayer entry" if "W-2" in label else "Source document / taxpayer entry"
    if not rule:
        rule = "Tax-year configuration or calculation rule"
    return (
        f'<tr class="{cls}"><td class="ln">{escape(line)}</td>'
        f'<td class="lbl">{escape(label)}</td>'
        f'<td class="amt">{money(value)}</td><td class="trace">{escape(source)}<br><span>{escape(rule)}</span></td></tr>'
    )


def page(title: str, subtitle: str, year: int, taxpayer: str, ssn: str, body_rows: str,
         footer: str = "") -> str:
    """One printable .page block (a single form or schedule)."""
    return f"""
  <div class="page">
    <div class="hdr">
      <div><h1>{escape(title)}</h1><div class="sub">{escape(subtitle)}</div></div>
      <div style="text-align:right;"><strong>Tax Year {year}</strong><br>
        <span class="sub">DRAFT — copy to official form</span></div>
    </div>
    <div class="taxpayer"><strong>Name:</strong> {escape(taxpayer)} &nbsp;&nbsp; <strong>SSN:</strong> {escape(ssn)}</div>
    <table>{body_rows}</table>
    {f'<div class="note">{footer}</div>' if footer else ''}
  </div>"""


DISCLAIMER = (
    "<strong>DRAFT / SIMULATION ONLY.</strong> This packet is a prototype-generated worksheet. "
    "It is not an official IRS form and must not be filed as-is. Transcribe these figures onto the "
    "official IRS forms and file them with the IRS (paper or an authorized e-file provider). "
    "Figures use a simplified subset of federal rules for the selected tax year and are not tax advice."
)


def wrap(title: str, pages_html: str) -> str:
    """Wrap one or more .page blocks into a full standalone HTML document."""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>{title}</title>
<style>
  body {{ font-family:"Times New Roman",Georgia,serif; margin:0; background:#e9e9e9; }}
  .page {{ position:relative; width:8.5in; min-height:11in; margin:20px auto; padding:0.6in;
           background:#fff; box-shadow:0 2px 12px rgba(0,0,0,.25); box-sizing:border-box;
           page-break-after:always; }}
  .watermark {{ position:fixed; top:45%; left:50%; transform:translate(-50%,-50%) rotate(-32deg);
           font-size:54px; color:rgba(200,0,0,.13); font-weight:bold; letter-spacing:5px;
           pointer-events:none; white-space:nowrap; z-index:0; }}
  .page > * {{ position:relative; z-index:1; }}
  h1 {{ font-size:20px; margin:0; }}
  .sub {{ font-size:11px; color:#333; }}
  .hdr {{ display:flex; justify-content:space-between; border-bottom:3px solid #000; padding-bottom:6px; }}
  .taxpayer {{ margin:10px 0 12px; font-size:13px; }}
  table {{ width:100%; border-collapse:collapse; font-size:13px; }}
  td {{ border-bottom:1px solid #ccc; padding:4px 6px; }}
  .ln {{ width:44px; color:#555; }}
  .amt {{ text-align:right; width:120px; font-variant-numeric:tabular-nums; }}
  .trace {{ width:190px; color:#666; font-size:9px; }}
  .trace span {{ color:#888; }}
  .map {{ font-size:11px; }}
  .map th {{ text-align:left; border-bottom:2px solid #000; padding:4px 6px; }}
  .map td {{ padding:4px 6px; }}
  .map .check {{ text-align:center; width:45px; }}
  h2 {{ font-size:15px; margin:16px 0 6px; }}
  tr.strong td {{ font-weight:bold; border-bottom:2px solid #000; }}
  .note {{ margin-top:12px; font-size:11px; color:#444; }}
  .refund {{ color:#0a7d28; font-weight:bold; }}
  .owed {{ color:#b00020; font-weight:bold; }}
  .disclaimer {{ font-size:10px; color:#a00; border:1px solid #a00; padding:8px; }}
  .toc {{ font-size:12px; }}
  .toc li {{ margin:3px 0; }}
  @media print {{ body {{ background:#fff; }} .page {{ box-shadow:none; margin:0; }} }}
</style></head>
<body>
<div class="watermark">DRAFT — NOT FOR FILING</div>
{pages_html}
</body></html>"""
