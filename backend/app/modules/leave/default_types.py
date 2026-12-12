"""The leave types every organization starts with (RUK-29).

Placeholder values, to verify (docs/open-questions.md, Q1-Q4 and Q7): HR confirms or edits them."""

from decimal import Decimal

ANNUAL = "Congé annuel"

DEFAULT_TYPES = [
    {
        "name": ANNUAL,
        "uses_balance": True,
        "is_annual": True,
        "accrual_days_per_month": Decimal("1.5"),
    },
    {
        "name": "Congé maladie",
        "uses_balance": False,
        "requires_document": True,
        "document_above_days": 4,
        "backdating_limit_days": 3,
    },
    {"name": "Congé sans solde", "uses_balance": False},
    {
        "name": "Congé exceptionnel",
        "uses_balance": False,
        "half_days_allowed": False,
        "fixed_days_per_event": Decimal(4),
    },
]
