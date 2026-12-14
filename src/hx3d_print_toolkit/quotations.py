"""Customer-safe quotation views built from internal print-order reports."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Literal

from .order import PrintOrderReport


@dataclass(frozen=True)
class CustomerQuote:
    reference: str
    currency_code: str
    issue_date: date
    valid_until: date | None
    status: Literal["draft", "sent", "accepted", "expired"]
    language: str
    quantity: int
    lines: tuple[dict[str, object], ...]
    subtotal: float
    discount: float
    tax: float
    total: float
    terms: str
    notes: str

    def to_dict(self) -> dict[str, object]:
        return {
            "reference": self.reference, "currency_code": self.currency_code,
            "issue_date": self.issue_date.isoformat(),
            "valid_until": self.valid_until.isoformat() if self.valid_until else None,
            "status": self.status, "language": self.language, "quantity": self.quantity,
            "lines": [dict(line) for line in self.lines], "subtotal": self.subtotal,
            "discount": self.discount, "tax": self.tax, "total": self.total,
            "terms": self.terms, "notes": self.notes,
        }


def create_customer_quote(
    report: PrintOrderReport, *, reference: str, issue_date: date,
    valid_until: date | None = None, status: str = "draft",
    terms: str = "", notes: str = "",
) -> CustomerQuote:
    """Create a customer-facing quote; never expose internal cost or profit fields."""
    if not isinstance(report, PrintOrderReport):
        raise ValueError("report must be a PrintOrderReport.")
    if not isinstance(reference, str) or not reference.strip():
        raise ValueError("reference must not be empty.")
    if not isinstance(issue_date, date):
        raise ValueError("issue_date must be a date.")
    if valid_until is not None and (not isinstance(valid_until, date) or valid_until < issue_date):
        raise ValueError("valid_until must be a date on or after issue_date.")
    if status not in {"draft", "sent", "accepted", "expired"}:
        raise ValueError("status must be draft, sent, accepted, or expired.")
    if not isinstance(terms, str) or not isinstance(notes, str):
        raise ValueError("terms and notes must be strings.")
    if report.currency_code is None:
        raise ValueError("report must include an explicit currency_code.")
    lines = tuple({
        "description": item.name, "quantity": item.quantity,
        "unit_price": item.unit_selling_price,
        "line_total": item.net_revenue,
    } for item in report.items)
    return CustomerQuote(
        reference=reference.strip(), currency_code=report.currency_code,
        issue_date=issue_date, valid_until=valid_until, status=status,
        language=report.language, quantity=report.quantity, lines=lines,
        subtotal=report.gross_revenue, discount=report.discount_amount,
        tax=report.tax_amount, total=report.customer_total,
        terms=terms, notes=notes,
    )
