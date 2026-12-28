"""What the client can do in the Review screen. Each is one change, and can be undone.

Seen is the version on the client's screen: the invoice's, or the row's for a row's own columns.
"""

from collections.abc import Callable

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.inward.review import edit
from app.inward.review.change import Changed, Work
from app.inward.review.columns import DETAILS
from app.inward.review.marks import Choice
from app.inward.review.sheet import ADDED, SheetInvoice, SheetRow
from app.setup.claims import NotAllowed
from app.storage.records import NotFound, check_version
from app.storage.tables import Claim, Client, InwardInvoice, InwardRow

# A new answer in one of these may be saved for next time
ANSWERS = ("gstin", "name", "hsn", "category", "blocked")


def change_cell(
    session: Session,
    client: Client,
    claim_id: int,
    row_id: int,
    seen: int,
    name: str,
    typed: object,
) -> Changed | None:
    """None if what was typed is already there."""
    work = Work(session, client, claim_id)
    invoice, row = _take(work, row_id, seen, of_invoice=name in DETAILS)
    rows = invoice.rows if name in DETAILS else [row]
    if not edit.change_cell(invoice, row, name, typed, work.lookups(invoice)):
        return None
    if invoice.is_added and name in ("gstin", "number"):
        _join_2b(work, invoice)
    elif name in ANSWERS:
        for each in rows:
            work.save_answers(invoice, each)
    return work.finish()


def add_row(session: Session, client: Client, claim_id: int, below: int | None = None) -> Changed:
    """Below the row the client clicked, for the same invoice. Without one, blank at the end."""
    work = Work(session, client, claim_id)
    if below is None:
        work.add(SheetRow(added=True))
    else:
        invoice, row = _take(work, below)
        _allow(not invoice.left_out)
        edit.add_row(invoice, row)
    return work.finish()


def remove_row(session: Session, client: Client, claim_id: int, row_id: int, seen: int) -> Changed:
    work = Work(session, client, claim_id)
    invoice, row = _take(work, row_id, seen)
    _allow(row.added or _is_offered(session, invoice, Choice.REMOVE_ROW))
    edit.remove_row(invoice, row)
    return work.finish()


def leave_out(
    session: Session, client: Client, claim_id: int, invoice_id: int, seen: int, *, out: bool
) -> Changed:
    """Leaves the whole invoice out of 1A, or brings it back."""
    work = Work(session, client, claim_id)
    invoice = _take_invoice(work, invoice_id, seen)
    _allow(not invoice.is_added and invoice.left_out is not out)
    invoice.left_out = out
    return work.finish()


def choose(
    session: Session, client: Client, claim_id: int, invoice_id: int, seen: int, choice: Choice
) -> Changed:
    """A choice for the whole invoice, picked below one of its errors or notes."""
    work = Work(session, client, claim_id)
    invoice = _take_invoice(work, invoice_id, seen)
    _allow(choice in _CHOICES and _is_offered(session, invoice, choice))
    _CHOICES[choice](work, invoice)
    return work.finish()


_CHOICES: dict[Choice, Callable[[Work, SheetInvoice], None]] = {
    Choice.USE_2B: lambda work, invoice: edit.use_2b_amounts(invoice),
    Choice.ENTERED_TWICE: lambda work, invoice: edit.use_2b_amounts(invoice),
    Choice.REMOVE_MATCH: lambda work, invoice: edit.remove_match(invoice, work.lookups(invoice)),
    Choice.PUT_BACK_DETAILS: lambda work, invoice: edit.put_back_details(
        invoice, work.lookups(invoice)
    ),
}


def _is_offered(session: Session, invoice: SheetInvoice, choice: Choice) -> bool:
    """Only what the last check offered on one of its rows."""
    query = select(InwardRow.errors, InwardRow.notes).where(InwardRow.invoice_id == invoice.id)
    marks = [mark for errors, notes in session.execute(query) for mark in (*errors, *notes)]
    return any(choice in mark.get("choices", ()) for mark in marks)


def _take(
    work: Work, row_id: int, seen: int | None = None, *, of_invoice: bool = False
) -> tuple[SheetInvoice, SheetRow]:
    record = work.session.scalar(
        select(InwardRow)
        .join(InwardInvoice, InwardInvoice.id == InwardRow.invoice_id)
        .where(InwardRow.id == row_id, InwardInvoice.claim_id == work.claim.id)
    )
    if record is None:
        raise NotFound
    if seen is not None and not of_invoice:
        check_version(record, seen)
    if of_invoice:
        invoice = _take_invoice(work, record.invoice_id, seen)
    else:
        [invoice] = work.take([record.invoice_id])
    return invoice, next(row for row in invoice.rows if row.id == row_id)


def _take_invoice(work: Work, invoice_id: int, seen: int) -> SheetInvoice:
    record = work.session.get(InwardInvoice, invoice_id)
    if record is None or record.claim_id != work.claim.id:
        raise NotFound
    check_version(record, seen)
    [invoice] = work.take([invoice_id])
    return invoice


def _join_2b(work: Work, added: SheetInvoice) -> None:
    """Once the GSTIN and number are of an invoice in 2B, the rows become that invoice's."""
    if target := find_2b(work, added):
        edit.move_rows(added, target, work.lookups(target))


def join_added_rows(session: Session, client: Client, claim: Claim) -> None:
    """After new files, a row the client added may be of an invoice that's now in 2B."""
    query = select(InwardInvoice.id).where(
        InwardInvoice.claim_id == claim.id, InwardInvoice.identity[0].astext == ADDED
    )
    if ids := set(session.scalars(query)):
        work = Work(session, client, claim.id)
        for invoice in work.take(ids):
            _join_2b(work, invoice)
        work.finish()


def find_2b(work: Work, added: SheetInvoice) -> SheetInvoice | None:
    """If an invoice and a note have the same number, the client's type of document decides."""
    if not (added.gstin and added.number):
        return None
    query = (
        select(InwardInvoice.id)
        .where(
            InwardInvoice.claim_id == work.claim.id,
            InwardInvoice.gstin == added.gstin,
            func.upper(InwardInvoice.number) == added.number.upper(),
            InwardInvoice.identity[0].astext != ADDED,
            ~InwardInvoice.left_out,
        )
        .order_by(InwardInvoice.document_type != added.document_type, InwardInvoice.position)
        .limit(1)
    )
    found = work.session.scalar(query)
    return work.take([found])[0] if found else None


def _allow(allowed: bool) -> None:
    if not allowed:
        raise NotAllowed
