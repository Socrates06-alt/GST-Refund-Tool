"""Reads invoices of the sheet from the database, and saves them back."""

from collections import defaultdict
from collections.abc import Collection, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.inward.review.sheet import INVOICE_FIELDS, ROW_FIELDS, SheetInvoice, SheetRow
from app.storage.tables import Claim, ClaimFile, InwardInvoice, InwardRow, TwoBDocument


def load_sheet(
    session: Session, claim: Claim, ids: Collection[int] | None = None
) -> dict[int, SheetInvoice]:
    """The claim's invoices by id, in the order of 1A. All of them, or only these."""
    query = select(InwardInvoice).where(InwardInvoice.claim_id == claim.id)
    if ids is not None:
        query = query.where(InwardInvoice.id.in_(ids))
    invoices = {
        invoice.id: SheetInvoice(**{name: getattr(invoice, name) for name in INVOICE_FIELDS})
        for invoice in session.scalars(query.order_by(InwardInvoice.position))
    }
    for invoice_id, rows in _rows_of(session, claim, ids).items():
        invoices[invoice_id].rows = [
            SheetRow(**{name: getattr(row, name) for name in ROW_FIELDS}) for row in rows
        ]
    attach_documents(session, invoices.values())
    return invoices


def attach_documents(session: Session, invoices: Collection[SheetInvoice]) -> None:
    ids = {invoice.document_id for invoice in invoices if invoice.document_id}
    query = (
        select(TwoBDocument, ClaimFile.month)
        .join(ClaimFile, ClaimFile.id == TwoBDocument.file_id)
        .where(TwoBDocument.id.in_(ids))
    )
    documents = {document.id: (document, month) for document, month in session.execute(query)}
    for invoice in invoices:
        invoice.document = documents.get(invoice.document_id)


def save_sheet(
    session: Session, claim: Claim, invoices: Sequence[SheetInvoice], before: Collection[int]
) -> None:
    """Saves these invoices with their rows.

    Before are the ids of the ones that were loaded. If one isn't given back, it's deleted, and
    so is a row that's in none of them any more. New ones get their ids here.
    """
    old_rows = {row.id: row for rows in _rows_of(session, claim, before).values() for row in rows}
    records = []
    for invoice in invoices:
        record = session.get(InwardInvoice, invoice.id) if invoice.id else None
        if record is None:
            record = InwardInvoice(id=invoice.id, claim_id=claim.id)
        for name in INVOICE_FIELDS:
            setattr(record, name, getattr(invoice, name))
        session.add(record)
        records.append(record)
    session.flush()

    rows = []
    for invoice, record in zip(invoices, records, strict=True):
        invoice.id = record.id
        for position, row in enumerate(invoice.rows, start=1):
            saved = old_rows.pop(row.id, None) or InwardRow(id=row.id)
            for name in ROW_FIELDS:
                setattr(saved, name, getattr(row, name))
            saved.invoice_id, saved.position = record.id, position
            session.add(saved)
            rows.append((row, saved))
    for gone in old_rows.values():
        session.delete(gone)
    session.flush()  # rows have moved by now, so they aren't deleted with their old invoice
    for row, saved in rows:
        row.id = saved.id

    for invoice_id in set(before) - {invoice.id for invoice in invoices}:
        session.delete(session.get(InwardInvoice, invoice_id))
    session.flush()


def _rows_of(
    session: Session, claim: Claim, ids: Collection[int] | None
) -> dict[int, list[InwardRow]]:
    query = (
        select(InwardRow)
        .join(InwardInvoice, InwardInvoice.id == InwardRow.invoice_id)
        .where(InwardInvoice.claim_id == claim.id)
        .order_by(InwardRow.invoice_id, InwardRow.position)
    )
    if ids is not None:
        query = query.where(InwardInvoice.id.in_(ids))
    rows = defaultdict(list)
    for row in session.scalars(query):
        rows[row.invoice_id].append(row)
    return rows
