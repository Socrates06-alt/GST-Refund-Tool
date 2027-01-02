"""The rate to suggest, once the client has changed the tax of a row.

The tax needs no suggestion here, as it always follows the value and the rate.
"""

from dataclasses import replace

from app.core.amounts import Amounts
from app.core.money import agree, tax_at
from app.core.source import Source
from app.outward.review.edit import join_alike
from app.outward.review.sheet import SheetInvoice, SheetRow
from app.review.cells import put
from app.review.check_amounts import tax_of
from app.review.correction import Correction, disagree
from app.review.correction import Part as PartOfRow


def find_correction(invoice: SheetInvoice, row: SheetRow, part: PartOfRow) -> Correction | None:
    """Only a rate with which the rows equal GSTR-1, as 1A can't differ from it."""
    if part is not PartOfRow.RATE or row not in invoice.used_rows or not disagree(row):
        return None
    for gstr1 in invoice.parts:
        rate = gstr1.rate
        if not rate or not agree(tax_at(row.value, rate), tax_of(row)):
            continue
        same = [each for each in invoice.rows if each is not row and each.rate == rate]
        if Amounts.of(*same, replace(row, rate=rate)).agrees_with(gstr1.amounts):
            return Correction(row.id, part, row.rate, rate, rate, {"rate": rate})
    return None


def correct(invoice: SheetInvoice, row: SheetRow, correction: Correction) -> None:
    """It counts as typed, so it stays when the claim is filled again."""
    for name, value in correction.cells.items():
        put(row, name, value, Source.TYPED)
    join_alike(invoice)
