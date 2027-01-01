"""Checks a document's type, number and date. They're the same on both sides."""

from datetime import date
from typing import Protocol

from app.core.dates import GST_START, Month, write_date
from app.core.document_number import MAX_LENGTH, check_number
from app.core.problems import Problem
from app.review.marks import Mark

CORRECT_DATE = "Correct the date from the bill, or leave the invoice out"
NUMBER_ERRORS = {
    Problem.MISSING: ("Number missing", "Type it from the bill"),
    Problem.TOO_LONG: ("Number too long", f"Use up to {MAX_LENGTH} characters"),
    Problem.SYMBOL: ("Symbol in the number", "Use only letters, digits, / and -"),
}


class HasDetails(Protocol):
    document_type: str
    number: str
    date: date | None
    unreadable: dict


def check_document_type(invoice: HasDetails, why: str = "") -> Mark | None:
    if invoice.document_type:
        return None
    line = "Pick invoice, credit note or debit note"
    return Mark("Document type missing", line, "document_type", why)


def number_finding(number: str) -> Mark | None:
    problem = check_number(number)
    return Mark(*NUMBER_ERRORS[problem], "number") if problem else None


def check_date(invoice: HasDetails, last_month: Month, today: date) -> Mark | None:
    """The last month is the claim's. A date before its first month is allowed."""
    date = invoice.date
    if date is None:
        name = "Date invalid" if "date" in invoice.unreadable else "Date missing"
        return Mark(name, "Type it from the bill, as dd-mm-yyyy", "date")
    if date < GST_START:
        return Mark("Date before GST", CORRECT_DATE, "date")
    if date > today:
        return Mark("Date in the future", "Correct it from the bill", "date")
    if date > last_month.last_day:
        ends = write_date(last_month.last_day)
        why = f"This invoice is dated {write_date(date)}, but the claim ends on {ends}."
        return Mark("Date after the claim", CORRECT_DATE, "date", why)
    return None
