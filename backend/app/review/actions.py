"""What every action in the review needs: taking up the right row, and only what's offered."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.review.change import Changed, Work
from app.review.listing import find_to_leave_out
from app.review.marks import Choice
from app.review.side import Side
from app.setup.claims import NotAllowed
from app.storage.records import NotFound, Outdated, check_version


def take_row(
    work: Work, row_id: int, seen: int | None = None, *, of_invoice: bool = False
) -> tuple[object, object]:
    """An invoice and one of its rows. Seen is the invoice's version if its details change."""
    tables = work.side.tables
    record = work.session.scalar(
        select(tables.rows)
        .join(tables.invoices, tables.invoices.id == tables.rows.invoice_id)
        .where(tables.rows.id == row_id, tables.invoices.claim_id == work.claim.id)
    )
    if record is None:
        raise NotFound
    if seen is not None and not of_invoice:
        check_version(record, seen)
    if of_invoice:
        invoice = take_invoice(work, record.invoice_id, seen)
    else:
        [invoice] = work.take([record.invoice_id])
    return invoice, next(row for row in invoice.rows if row.id == row_id)


def take_invoice(work: Work, invoice_id: int, seen: int) -> object:
    record = work.session.get(work.side.tables.invoices, invoice_id)
    if record is None or record.claim_id != work.claim.id:
        raise NotFound
    check_version(record, seen)
    [invoice] = work.take([invoice_id])
    return invoice


def is_offered(
    session: Session,
    side: Side,
    invoice_id: int,
    choice: Choice,
    option: str = "",
    row_id: int | None = None,
) -> bool:
    """Only what the last check offered on one of its rows, or on this row."""
    rows = side.tables.rows
    query = select(rows.errors, rows.notes).where(rows.invoice_id == invoice_id)
    if row_id is not None:
        query = query.where(rows.id == row_id)
    marks = [mark for errors, notes in session.execute(query) for mark in (*errors, *notes)]
    if option:
        return any(
            mark.get("pick") == choice and option in [one["value"] for one in mark["options"]]
            for mark in marks
        )
    return any(choice in mark.get("choices", ()) for mark in marks)


def leave_out_found(work: Work, statuses: Sequence[str], search: str, count: int) -> Changed:
    """Leaves out every invoice the filter finds. Count is how many the client was told."""
    found = find_to_leave_out(work.session, work.side, work.claim, statuses, search)
    allow(bool(found))
    if len(found) != count:
        raise Outdated
    for invoice in work.take(found):
        invoice.left_out = True
    return work.finish()


def allow(allowed: bool) -> None:
    if not allowed:
        raise NotAllowed
