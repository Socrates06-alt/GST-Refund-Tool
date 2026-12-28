"""Checks the columns that are the same on every row of an invoice."""

from app.core.dates import GST_START, Month, write_date
from app.core.document_number import MAX_LENGTH, check_number
from app.core.problems import Problem, Unreadable
from app.core.text import MAX_NAME
from app.inward.review.context import Context
from app.inward.review.marks import Mark
from app.inward.review.sheet import SheetInvoice
from app.setup.wording import gstin_finding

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
        _number(invoice),
        _date(invoice, context),
        _period(invoice),
    ]
    return [mark for mark in found if mark]


def _supply_type(invoice: SheetInvoice) -> Mark | None:
    if invoice.supply_type:
        return None
    return Mark("Supply type missing", "Pick the type", "supply_type")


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


def _number(invoice: SheetInvoice) -> Mark | None:
    problem = check_number(invoice.number)
    return Mark(*NUMBER_ERRORS[problem], "number") if problem else None


def _date(invoice: SheetInvoice, context: Context) -> Mark | None:
    date = invoice.date
    if date is None:
        name = "Date invalid" if "date" in invoice.unreadable else "Date missing"
        return Mark(name, "Type it as dd-mm-yyyy", "date")
    if date < GST_START:
        return Mark("Date before GST", f"It can't be before {write_date(GST_START)}", "date")
    if date > context.today:
        return Mark("Date in the future", "Check it with the bill", "date")
    if date > context.last_month.last_day:
        line = "Check the date, or leave the invoice out"
        return Mark("Date after the claim", line, "date")
    return None


def _period(invoice: SheetInvoice) -> Mark | None:
    try:
        Month.read(invoice.return_period)
    except Unreadable:
        return Mark("2B period invalid", "Type it as mm-yyyy", "return_period")
    return None
