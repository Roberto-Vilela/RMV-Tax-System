"""Pre-print diagnostics for the manual filing workflow."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from tax_engine.forms.reconciliation import reconcile_result
from tax_engine.states.massachusetts import MassachusettsResult


def validate_return(*, payload, federal, state_result: MassachusettsResult | None = None) -> dict:
    errors: list[dict] = []
    warnings: list[dict] = []
    checks: list[dict] = []

    reconciliation = reconcile_result(federal)
    if reconciliation:
        errors.append({"code": "FEDERAL_RECONCILIATION", "message": "; ".join(reconciliation)})
    else:
        checks.append({"code": "FEDERAL_RECONCILIATION", "status": "pass", "message": "Form 1040 totals reconcile."})

    if payload.qualified_dividends > payload.dividends:
        errors.append({"code": "QUALIFIED_DIVIDENDS", "message": "Qualified dividends cannot exceed total dividends."})

    if payload.state == "MA" and state_result is not None:
        checks.append({"code": "MA_WORKSHEET", "status": "pass", "message": "MA resident W-2 worksheet calculated."})
        warnings.extend({"code": "MA_SCOPE", "message": message} for message in state_result.warnings)
    elif payload.state == "none":
        checks.append({"code": "STATE_SELECTION", "status": "pass", "message": "Federal-only return selected."})

    if federal.amount_owed > 0 and payload.federal_withheld == 0 and payload.estimated_payments == 0:
        warnings.append({"code": "NO_FEDERAL_PAYMENTS", "message": "Federal amount owed has no withholding or estimated payments entered."})
    if payload.return_filing_date and payload.return_filing_date > date(payload.year + 1, 4, 15):
        warnings.append({"code": "PAST_DUE", "message": "Return is after the standard April 15 due date; confirm extension, penalties and interest."})
    if payload.state == "MA" and state_result and state_result.amount_owed > 0 and payload.ma_withheld == 0:
        warnings.append({"code": "NO_MA_PAYMENTS", "message": "MA amount owed has no state withholding entered."})

    return {
        "ready_to_print": not errors,
        "errors": errors,
        "warnings": warnings,
        "checks": checks,
        "manual_review_required": bool(warnings),
        "official_submission": False,
    }
