"""Initial validated XFA bindings for schedules supported by the engine."""
from __future__ import annotations

SCHEDULE_CODES = {
    "Schedule 1": "f1040s1",
    "Schedule B": "f1040sb", "Schedule C": "f1040sc", "Schedule SE": "f1040sse",
    "Schedule 2": "f1040s2", "Schedule 3": "f1040s3", "Schedule A": "f1040sa",
    "Schedule D": "f1040sd", "Schedule 8812": "f1040s8812", "Form 8863": "f8863",
}

DRAW_MAPS = {
    "Schedule 1": {"business": "Ln3", "unemployment": "Ln7", "total_additional": "Ln10", "se_deduction": "Ln15", "adjustments": "Ln26"},
    "Schedule B": {"interest": "Ln2", "dividends": "Ln6"},
    "Schedule C": {"profit": "Ln31"},
    "Schedule SE": {"net_profit": "Ln2", "net_earnings": "Ln4c", "se_tax": "Ln12", "deduction": "Ln13"},
    "Schedule 2": {"se_tax": "Ln4"},
    "Schedule 3": {"education_nonrefundable": "Ln3", "saver_credit": "Ln4", "total_nonrefundable": "Ln8", "education_refundable": "Ln13c"},
    "Schedule A": {"medical_expenses": "Ln1", "medical_floor": "Ln3", "medical_deductible": "Ln4", "salt": "Ln5e", "mortgage_interest": "Ln8e", "charitable": "Ln11", "total_itemized": "Ln17"},
    "Schedule D": {"short_term": "Ln7", "long_term": "Ln15", "net_gain": "Ln16", "allowed_loss": "Ln21"},
    "Schedule 8812": {"qualifying_children": "Ln4", "other_dependents": "Ln6", "ctc": "Ln14", "actc": "Ln27"},
    "Form 8863": {"education_expenses": "Ln1", "refundable": "Ln8", "nonrefundable": "Ln19"},
}
