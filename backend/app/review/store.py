"""Reads invoices of a sheet from the database, and saves them back."""

from collections import defaultdict
from collections.abc import Collection, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.review.sheet import names_of
from app.review.side import Tables
from app.storage.tables import Claim


def load_sheet(
    session: Session, tables: Tables, claim: Claim, ids: Collection[int] | None = None
) -> dict[int, object]:
    """The claim's invoices by id, in the order of 1A. All of them, or only these."""
    query = select(tables.invoices).where(tables.invoices.claim_id == claim.id)
    if ids is not None:
        query = query.where(tables.invoices.id.in_(ids))
    invoices = {
        record.id: _copy(record, tables.invoice)
        for record in session.scalars(query.order_by(tables.invoices.position))
    }
    for invoice_id, rows in _rows_of(session, tables, claim, ids).items():
        invoices[invoice_id].rows = [_copy(row, tables.row) for row in rows]
    tables.attach(session, claim, invoices.values())
    return invoices


def _copy(record: object, kind: type) -> object:
    return kind(**{name: getattr(record, name) for name in names_of(kind)})


def save_sheet(
    session: Session,
    tables: Tables,
    claim: Claim,
    invoices: Sequence[object],
    before: Collection[int],
) -> None:
    """Saves these invoices with their rows.

    Before are the ids of the ones that were loaded. If one isn't given back, it's deleted, and
    so is a row that's in none of them any more. New ones get their ids here.
    """
    loaded = _rows_of(session, tables, claim, before).values()
    old_rows = {row.id: row for rows in loaded for row in rows}
    query = select(tables.invoices).where(tables.invoices.id.in_(before))
    saved_before = {record.id: record for record in session.scalars(query)}
    records = []
    for invoice in invoices:
        record = saved_before.get(invoice.id)
        if record is None:
            record = tables.invoices(id=invoice.id, claim_id=claim.id)
        for name in names_of(tables.invoice):
            setattr(record, name, getattr(invoice, name))
        session.add(record)
        records.append(record)
    session.flush()

    rows = []
    for invoice, record in zip(invoices, records, strict=True):
        invoice.id = record.id
        for position, row in enumerate(invoice.rows, start=1):
            saved = old_rows.pop(row.id, None) or tables.rows(id=row.id)
            for name in names_of(tables.row):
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
        session.delete(saved_before[invoice_id])
    session.flush()


def _rows_of(
    session: Session, tables: Tables, claim: Claim, ids: Collection[int] | None
) -> dict[int, list]:
    query = (
        select(tables.rows)
        .join(tables.invoices, tables.invoices.id == tables.rows.invoice_id)
        .where(tables.invoices.claim_id == claim.id)
        .order_by(tables.rows.invoice_id, tables.rows.position)
    )
    if ids is not None:
        query = query.where(tables.invoices.id.in_(ids))
    rows = defaultdict(list)
    for row in session.scalars(query):
        rows[row.invoice_id].append(row)
    return rows
