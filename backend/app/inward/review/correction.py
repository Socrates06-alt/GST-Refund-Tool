"""The tax or the rate to suggest, once the client has changed the value, rate or tax of a row."""

from dataclasses import replace

from app.core.amounts import Amounts
from app.core.source import Source
from app.inward.review.bill import claims_more
from app.inward.review.edit import follow, join_alike, work_out_taxes
from app.inward.review.sheet import SheetInvoice, SheetRow
from app.lists.gst_rates import RateAnswer, judge_rate, rate_from_tax
from app.review.cells import put
from app.review.check_amounts import tax_of
from app.review.correction import HEADS, Correction, Part, disagree


def find_correction(invoice: SheetInvoice, row: SheetRow, part: Part) -> Correction | None:
    if invoice.two_b is None or invoice.left_out or not disagree(row):
        return None
    return _tax(invoice, row) if part is Part.TAX else _rate(invoice, row)


def _tax(invoice: SheetInvoice, row: SheetRow) -> Correction | None:
    """Under the heads 2B has. Never one that would claim more than 2B."""
    theirs = invoice.two_b.amounts
    if not theirs.tax or not _is_real(invoice, row):
        return None
    new = replace(row)
    work_out_taxes(invoice, new)
    others = [each for each in invoice.rows if each is not row]
    if claims_more(invoice.two_b, Amounts.of(*others, new).each[1:], theirs.each[1:]):
        return None
    cells = {head: getattr(new, head) for head in HEADS}
    return Correction(row.id, Part.TAX, tax_of(row), tax_of(new), row.rate, cells)


def _rate(invoice: SheetInvoice, row: SheetRow) -> Correction | None:
    """Only a real GST rate, and never one such as 8.06%."""
    is_note = invoice.two_b.is_note
    rate = rate_from_tax(row.value, tax_of(row), invoice.rate_date, is_note=is_note)
    if rate is None or not _is_real(invoice, replace(row, rate=rate)):
        return None
    return Correction(row.id, Part.RATE, row.rate, rate, rate, {"rate": rate})


def _is_real(invoice: SheetInvoice, row: SheetRow) -> bool:
    judged = judge_rate(row.rate, invoice.rate_date, row.hsn, is_note=invoice.two_b.is_note)
    return judged not in (RateAnswer.NOT_LISTED, RateAnswer.WRONG_HSN)


def correct(invoice: SheetInvoice, row: SheetRow, correction: Correction) -> None:
    """They count as typed, so they stay when the claim is filled again."""
    for name, amount in correction.cells.items():
        put(row, name, amount, Source.TYPED if amount is not None else None)
    follow(invoice)
    join_alike(invoice)
