# RMV - TAX Soluções — Tax Return (federal + MA worksheet)

Individual (US) tax preparation app (*tax return worksheet*), supporting
tax years **2021, 2022, 2023, 2024 and 2025**. Generates a **simulated
copy** of Form 1040 (marked as *SIMULATION — NOT FOR FILING*).

> ⚠️ **Manual preparation only.** The system does not transmit to the IRS or
> the Massachusetts DOR. The result must be reviewed and transcribed onto the
> official forms. The current MA layer only supports full-year residents with
> W-2 income; part-year/nonresident and unmodeled cases are blocked.

## Structure

```
tax_engine/
  years/            # per-year tax parameters (versioned JSON): brackets, deductions, CTC
  calculator.py     # calculation engine (Decimal, whole dollars)
  config.py         # loads and validates supported years
  forms/form1040.py # renders a simulated 1040 copy as HTML (printable/PDF)
app/
  main.py           # FastAPI API + form routes + serves the wizard
  db.py             # local SQLite persistence (data/returns.db) — NO login
  static/           # web wizard (HTML/CSS/JS): 5-step guided interview
demo.py             # generates samples in output/1040_<year>.html
tests/              # per-year and per-rule coverage (pytest)
```

## Usage

### Web app (wizard + persistence)

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
# open http://localhost:8000
```

The wizard guides you through 5 steps (basics → income → deductions →
dependents → result), saves returns locally, and generates the simulated
1040 copy ("View / Print 1040" → Ctrl+P → *Save as PDF*).

> No authentication in this prototype — returns are stored in `data/returns.db`.

### Command line

```bash
python3 demo.py           # generates samples for all years in output/
python3 demo.py 2024      # 2024 only
python3 -m pytest -q      # tests
```

## API (main routes)

| Method | Route | Description |
|---|---|---|
| GET | `/api/years` | supported years |
| POST | `/api/compute` | compute (without saving) |
| POST | `/api/validate` | pre-print review without saving |
| POST | `/api/returns` | compute and save |
| GET | `/api/returns` | list saved returns |
| GET/DELETE | `/api/returns/{id}` | get / delete |
| GET | `/form/{id}` | simulated 1040 copy (HTML) |
| POST | `/form/preview` | 1040 preview without saving |
| GET | `/packet/{id}` | full draft packet (1040 + schedules) |
| POST | `/packet/preview` | full packet preview |

`/api/compute` also returns the list of **required schedules** based on the
data. When `state` is `MA`, the response contains `state` and `late_return`
separate from the federal result. Penalties/interest are planning estimates
only. The `validation` field reports whether totals reconcile, which
warnings require review, and whether the packet is ready to print.

MA W-2 example:

```bash
curl -s -X POST http://localhost:8765/api/compute \
  -H 'Content-Type: application/json' \
  -d '{"year":2024,"filing_status":"single","state":"MA","ma_residency":"resident","wages":50000,"federal_withheld":6000,"ma_withheld":3000,"return_filing_date":"2026-08-18"}'
```

## Generated attachments / schedules

The draft packet (**"copy onto the official IRS form"**) includes Form 1040
and, automatically, the applicable schedules:

| Schedule | Trigger |
|---|---|
| **Schedule 1** | above-the-line adjustments or unemployment income |
| **Schedule B** | interest + dividends > $1,500 |
| **Schedule A** | when itemizing exceeds the standard deduction |
| **Schedule 8812** | qualifying children or other dependents (CTC) |

A cover page lists the packet contents and the source documents you need to
gather separately (W-2, 1099s). Everything is watermarked
**DRAFT — NOT FOR FILING**.

## How it calculates (prototype scope)

- Income: wages (W-2), interest (1099-INT), ordinary dividends (1099-DIV),
  unemployment (1099-G).
- Above-the-line adjustments (Schedule 1) reduce AGI.
- Deduction: greater of the **standard deduction** (with 65+/blind add-on)
  and **itemizing (Schedule A)** — SALT capped at $10k, medical above 7.5%
  of AGI, mortgage interest, charitable donations.
- Tax: progressive bracket table by filing status and year.
- Credits: **Child Tax Credit** + *Credit for Other Dependents* (with phaseout).
- Result: refund or amount owed vs. withholding/payments.

## Adding a new year

Just create `tax_engine/years/<year>.json` with that year's official
parameters — no code changes required.

## Roadmap (next phases)

1. ✅ Itemizing (Schedule A) and above-the-line adjustments.
2. ✅ Web wizard (guided interview) + local persistence.
3. **EITC** and additional credits (requires full per-year lookup tables).
4. Login / multi-user support (deferred by request).
5. Form 1/1-NR-PY, Schedule HC, and complete MA state rules/credits.
6. Production security, authentication, backup, and professional tax review.
7. IRS/DOR e-file only as a separate project, with authorization, schemas,
   business rules, and official certification tests.
