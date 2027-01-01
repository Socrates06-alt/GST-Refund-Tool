"""Checks the columns that are the same on every row of an invoice."""

from app.core.dates import Month
from app.core.problems import Unreadable
from app.core.text import MAX_NAME
from app.inward.review.context import Context
from app.inward.review.sheet import SheetInvoice
from app.review.check_details import check_date, check_document_type, number_finding
from app.review.marks import Mark
from app.setup.wording import gstin_finding


def check_details(invoice: SheetInvoice, context: Context) -> list[Mark]:
    found = [
        _supply_type(invoice),
        _gstin(invoice, context),
        _name(invoice),
        check_document_type(invoice),
        number_finding(invoice.number),
        check_date(invoice, context.last_month, context.today),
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


def _period(invoice: SheetInvoice) -> Mark | None:
    try:
        Month.read(invoice.return_period)
    except Unreadable:
        return Mark("2B period invalid", "Type it as mm-yyyy, such as 03-2025", "return_period")
    return None
