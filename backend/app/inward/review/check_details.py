"""Checks the columns that are the same on every row of an invoice."""

from app.core.dates import GST_START, Month, write_date
from app.core.document_number import MAX_LENGTH, check_number
from app.core.problems import Problem, Unreadable
from app.core.text import MAX_NAME
from app.inward.review.context import Context
from app.inward.review.marks import Mark
from app.inward.review.sheet import SheetInvoice
from app.setup.wording import gstin_finding

CORRECT_DATE = "Correct the date from the bill, or leave the invoice out"
NUMBER_ERRORS = {
    Problem.MISSING: ("Number missing", "Type it from the bill"),
    Problem.TOO_LONG: ("Number too long", f"Use up to {MAX_LENGTH} characters"),
    Problem.SYMBOL: ("Symbol in the number", "Use only letters, digits, / and -"),
}


def check_details(invoice: SheetInvoice, context: Context) -> list[Mark]:
    found = [
        _supply_type(invoice),
        _gstin(invoice, context),
        _name(invoice),
        _document_type(invoice),
        number_finding(invoice.number),
        _date(invoice, context),
        _period(invoice),
    ]
    return [mark for mark in found if mark]


def _supply_type(invoice: SheetInvoice) -> Mark | None:
    if invoice.supply_type:
        return None
    line = "Pick Registered Persons if the bill has GST on it, or Reverse Charge if it doesn't"
    return Mark("Supply type missing", line, "supply_type")


def _gstin(invoice: SheetInvoice, context: Context) -> Mark | None:
    finding = gstin_finding(invoice.gstin, context.client_gstin)
    return finding and Mark(finding.name, finding.line, finding.field)


def _name(invoice: SheetInvoice) -> Mark | None:
    if not invoice.name:
        return Mark("Name missing", "Type the supplier's name", "name")
    if len(invoice.name) > MAX_NAME:
        return Mark("Name too long", f"Use up to {MAX_NAME} characters", "name")
    return None


def _document_type(invoice: SheetInvoice) -> Mark | None:
    if invoice.document_type:
        return None
    line = "Pick invoice, credit note or debit note"
    return Mark("Document type missing", line, "document_type")


def number_finding(number: str) -> Mark | None:
    problem = check_number(number)
    return Mark(*NUMBER_ERRORS[problem], "number") if problem else None


def _date(invoice: SheetInvoice, context: Context) -> Mark | None:
    date = invoice.date
    if date is None:
        name = "Date invalid" if "date" in invoice.unreadable else "Date missing"
        return Mark(name, "Type it from the bill, as dd-mm-yyyy", "date")
    if date < GST_START:
        return Mark("Date before GST", CORRECT_DATE, "date")
    if date > context.today:
        return Mark("Date in the future", "Correct it from the bill", "date")
    last_day = context.last_month.last_day
    if date > last_day:
        ends = write_date(last_day)
        why = f"This invoice is dated {write_date(date)}, but the claim ends on {ends}."
        return Mark("Date after the claim", CORRECT_DATE, "date", why)
    return None


def _period(invoice: SheetInvoice) -> Mark | None:
    try:
        Month.read(invoice.return_period)
    except Unreadable:
        return Mark("2B period invalid", "Type it as mm-yyyy, such as 03-2025", "return_period")
    return None
