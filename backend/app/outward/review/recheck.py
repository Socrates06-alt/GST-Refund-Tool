"""Checks saved outward documents, and keeps what was found on each row."""

from collections.abc import Collection
from datetime import date

from sqlalchemy.orm import Session

from app.core.dates import today_in_india
from app.outward.from_gstr1 import SupplyType
from app.outward.review.check_invoice import check_invoice
from app.outward.review.check_row import Context, missing_hsn
from app.outward.review.sheet import SheetInvoice, SheetRow
from app.outward.review.store import TABLES
from app.outward.review.suggestions import Suggestions, load_suggestions
from app.review.found import save_found, to_saved
from app.review.others import find_others, same_number
from app.review.store import load_sheet
from app.storage.tables import Claim, Client, OutwardInvoice, OutwardRow


def recheck(
    session: Session,
    client: Client,
    claim: Claim,
    ids: Collection[int] | None = None,
    *,
    today: date | None = None,
) -> set[int]:
    """Checks the whole claim, or only these documents and those whose suggestion has changed."""
    suggestions = load_suggestions(session, claim)
    if ids is not None:
        ids = {*ids, *_suggested_before(suggestions)}
    context = Context(claim.last, today or today_in_india(), suggestions)
    sheet = load_sheet(session, TABLES, claim, ids)
    others = find_others(session, TABLES, client, claim, ids, _may_clash)
    save_found(
        session,
        OutwardRow,
        (
            (row.id, marks)
            for invoice_id, invoice in sheet.items()
            for row, marks in zip(
                invoice.rows, check_invoice(invoice, others[invoice_id], context), strict=True
            )
        ),
    )
    return set(sheet)


def _suggested_before(suggestions: Suggestions) -> set[int]:
    """Documents that had another suggestion the last time, or another number of rows to fill."""
    found = set()
    for blank in suggestions.blanks:
        if not blank.items and not blank.gstin:
            continue  # it never has one
        row = SheetRow(items=blank.items, groups=blank.groups, rate=blank.rate)
        row.hsn_options = blank.options
        invoice = SheetInvoice(
            gstin=blank.gstin, name=blank.name, document_type=blank.document_type
        )
        if to_saved(missing_hsn(invoice, row, suggestions)) not in blank.saved:
            found.add(blank.invoice_id)
    return found


def clashing(session: Session, claim: Claim, ids: Collection[int]) -> set[int]:
    """The claim's other documents with the same number as one of these."""
    return same_number(session, TABLES, claim, ids, _may_clash)


def _may_clash(mine: type[OutwardInvoice], other: type[OutwardInvoice]) -> tuple:
    """B2C-Small has the same number in every claim."""
    small = SupplyType.B2C_SMALL
    return mine.supply_type != small, other.supply_type != small
