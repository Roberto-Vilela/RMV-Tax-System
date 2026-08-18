"""FastAPI app: tax computation, simulated 1040 rendering, local persistence.

Local workspace ownership is enforced with a signed browser cookie. This is
not a hosted authentication system and must not be used as one.
"""
from __future__ import annotations

from dataclasses import asdict
from decimal import Decimal
import hashlib
import hmac
import os
import secrets
import tempfile
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, HTMLResponse
from starlette.background import BackgroundTask
from fastapi.staticfiles import StaticFiles

from .models import SaveReturnRequest, TaxReturnData
from tax_engine.calculator import TaxReturnInput, compute
from tax_engine.config import SUPPORTED_YEARS
from tax_engine.late_returns import estimate_past_due
from tax_engine.states.massachusetts import calculate_massachusetts
from tax_engine.validation import validate_return
from tax_engine.forms import applicable_schedules, render_html, render_packet
from tax_engine.forms.official_catalog import catalog as official_forms_catalog
from tax_engine.forms.official_xfa import fill_form1040

from . import db

app = FastAPI(title="RMV - TAX Soluções — Tax Return (Prototype)", version="0.2.0")
STATIC = Path(__file__).parent / "static"


@app.on_event("startup")
def _startup() -> None:
    db.init_db()


ReturnPayload = TaxReturnData
SavePayload = SaveReturnRequest

OWNER_COOKIE = "rmv_workspace"
SESSION_SECRET = os.getenv("RMV_SESSION_SECRET", "local-only-change-me")


def _sign_owner(owner_id: str) -> str:
    signature = hmac.new(SESSION_SECRET.encode(), owner_id.encode(), hashlib.sha256).hexdigest()
    return f"{owner_id}.{signature}"


def _owner_from_cookie(value: str | None) -> str | None:
    if not value or "." not in value:
        return None
    owner_id, signature = value.rsplit(".", 1)
    if not owner_id or not hmac.compare_digest(_sign_owner(owner_id), value):
        return None
    return owner_id


def current_owner(request: Request, response: Response) -> str:
    owner_id = _owner_from_cookie(request.cookies.get(OWNER_COOKIE))
    if owner_id is None:
        owner_id = secrets.token_urlsafe(24)
        response.set_cookie(OWNER_COOKIE, _sign_owner(owner_id), httponly=True, samesite="lax", secure=False, max_age=60 * 60 * 24 * 365)
    return owner_id


def _to_input(p: ReturnPayload) -> TaxReturnInput:
    fields = {k: v for k, v in p.model_dump().items() if k not in {
        "taxpayer_name", "state", "ma_residency", "ma_withheld",
        "return_filing_date", "tax_payment_date",
    }}
    return TaxReturnInput(**fields)


def _result_dict(res) -> dict:
    d = asdict(res)
    return {k: (float(v) if isinstance(v, Decimal) else v) for k, v in d.items()
            if k != "lines"} | {
        "lines": {k: float(v) for k, v in res.lines.items()}
    }


def _compute_package(p: ReturnPayload) -> tuple[TaxReturnInput, object, dict | None, dict, dict | None]:
    inp = _to_input(p)
    federal = compute(inp)
    state_result = None
    if p.state == "MA":
        state_result = calculate_massachusetts(inp, residency=p.ma_residency, withholding=p.ma_withheld)
    federal_dict = _result_dict(federal)
    federal_due = federal.amount_owed
    state_dict = None
    if state_result:
        state_dict = {k: (float(v) if isinstance(v, Decimal) else list(v) if isinstance(v, tuple) else v)
                      for k, v in asdict(state_result).items()}
    late = {
        "federal": estimate_past_due(
            tax_year=inp.year, tax_due=federal_due,
            filing_date=p.return_filing_date,
            payment_date=p.tax_payment_date, federal=True,
        )
    }
    if state_result:
        late["ma"] = estimate_past_due(
            tax_year=inp.year, tax_due=state_result.amount_owed,
            filing_date=p.return_filing_date, payment_date=p.tax_payment_date, federal=False,
        )
    return inp, federal, state_dict, federal_dict, late


@app.get("/api/years")
def years() -> dict:
    return {"years": SUPPORTED_YEARS}


@app.get("/api/official-forms")
def official_forms() -> dict:
    """Expose template readiness without claiming that any form is production-ready."""
    return {"forms": official_forms_catalog(Path(__file__).resolve().parent.parent)}


@app.post("/api/compute")
def api_compute(p: ReturnPayload) -> dict:
    try:
        inp, res, state_result, out, late = _compute_package(p)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    out["schedules"] = applicable_schedules(inp, res)
    out["state"] = state_result
    out["late_return"] = late
    out["validation"] = validate_return(payload=p, federal=res,
                                         state_result=state_result and calculate_massachusetts(
                                             inp, residency=p.ma_residency, withholding=p.ma_withheld))
    out["scope"] = {
        "federal_and_state_are_calculated_separately": True,
        "efile": False,
        "manual_transfer_required": True,
    }
    return out


@app.post("/api/validate")
def api_validate(p: ReturnPayload) -> dict:
    """Run pre-print diagnostics without saving or generating a PDF."""
    try:
        inp = _to_input(p)
        federal = compute(inp)
        state_result = calculate_massachusetts(inp, residency=p.ma_residency, withholding=p.ma_withheld) if p.state == "MA" else None
        return validate_return(payload=p, federal=federal, state_result=state_result)
    except ValueError as exc:
        return {
            "ready_to_print": False,
            "errors": [{"code": "INPUT_OR_SCOPE", "message": str(exc)}],
            "warnings": [], "checks": [], "manual_review_required": True,
            "official_submission": False,
        }


@app.post("/api/returns")
def api_save(p: SavePayload, owner_id: str = Depends(current_owner)) -> dict:
    try:
        _, res, _, result_dict, _ = _compute_package(p.data)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    rid = db.save_return(p.label, p.data.model_dump(mode="json"), result_dict, owner_id)
    return {"id": rid}


@app.get("/api/returns")
def api_list(owner_id: str = Depends(current_owner)) -> dict:
    return {"returns": db.list_returns(owner_id)}


@app.get("/api/returns/{return_id}")
def api_get(return_id: int, owner_id: str = Depends(current_owner)) -> dict:
    r = db.get_return(return_id, owner_id)
    if not r:
        raise HTTPException(status_code=404, detail="Return not found")
    return r


@app.delete("/api/returns/{return_id}")
def api_delete(return_id: int, owner_id: str = Depends(current_owner)) -> dict:
    if not db.delete_return(return_id, owner_id):
        raise HTTPException(status_code=404, detail="Return not found")
    return {"deleted": return_id}


@app.get("/form/{return_id}", response_class=HTMLResponse)
def form_saved(return_id: int, owner_id: str = Depends(current_owner)) -> str:
    r = db.get_return(return_id, owner_id)
    if not r:
        raise HTTPException(status_code=404, detail="Return not found")
    res = compute(_to_input(ReturnPayload(**r["payload"])))
    return render_html(res, taxpayer_name=r["payload"].get("taxpayer_name", "SAMPLE TAXPAYER"))


@app.post("/form/preview", response_class=HTMLResponse)
def form_preview(p: ReturnPayload) -> str:
    res = compute(_to_input(p))
    return render_html(res, taxpayer_name=p.taxpayer_name)


@app.post("/official/form1040/preview", response_class=FileResponse)
def official_form1040_preview(p: ReturnPayload) -> FileResponse:
    """Return a filled official-template PDF; this endpoint is still beta/XFA."""
    try:
        inp = _to_input(p)
        res = compute(inp)
        handle = tempfile.NamedTemporaryFile(prefix="rmv-1040-", suffix=".pdf", delete=False)
        handle.close()
        path = fill_form1040(inp.year, res.lines, handle.name)
    except (OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    cleanup = BackgroundTask(lambda: os.unlink(path) if path.exists() else None)
    return FileResponse(path, media_type="application/pdf", filename=f"RMV-Form-1040-{inp.year}.pdf", background=cleanup)


@app.get("/packet/{return_id}", response_class=HTMLResponse)
def packet_saved(return_id: int, owner_id: str = Depends(current_owner)) -> str:
    r = db.get_return(return_id, owner_id)
    if not r:
        raise HTTPException(status_code=404, detail="Return not found")
    p = ReturnPayload(**r["payload"])
    return render_packet(_to_input(p), taxpayer_name=p.taxpayer_name)


@app.post("/packet/preview", response_class=HTMLResponse)
def packet_preview(p: ReturnPayload) -> str:
    return render_packet(_to_input(p), taxpayer_name=p.taxpayer_name)


app.mount("/", StaticFiles(directory=str(STATIC), html=True), name="static")
