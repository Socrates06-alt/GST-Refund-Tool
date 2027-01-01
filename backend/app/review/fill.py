"""Saves a side that was filled from the files, and keeps what the client changed in it."""

from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.core.side_name import SideName
from app.core.source import Source
from app.review.side import Tables
from app.storage.tables import Base, Change, Claim

type Identity = tuple[str, ...]


@dataclass(frozen=True)
class FilledInvoice:
    """An invoice to be saved, by the names of its columns."""

    identity: Identity
    known: Mapping[str, object]  # such as its match. Saved even if the client changed the invoice
    details: Mapping[str, object]
    rows: Sequence[Mapping[str, object]]


def numbered(identities: Iterable[Identity]) -> list[Identity]:
    """If the same document comes twice, the second is numbered 2."""
    seen: Counter = Counter()
    result = []
    for identity in identities:
        seen[identity] += 1
        result.append((*identity, str(seen[identity])))
    return result


def by_identity(session: Session, tables: Tables, claim: Claim) -> dict[Identity, Base]:
    """The invoices as saved now."""
    query = select(tables.invoices).where(tables.invoices.claim_id == claim.id)
    return {tuple(invoice.identity): invoice for invoice in session.scalars(query)}


def save_filled(
    session: Session,
    tables: Tables,
    claim: Claim,
    filled: Sequence[FilledInvoice],
    before: Mapping[Identity, Base],
) -> None:
    """In this order. Invoices the client changed keep their details and rows.

    Before are the invoices filled last time. Those not filled any more are deleted.
    """
    changed = _changed_by_client(session, tables, claim)
    identities = {one.identity for one in filled}
    for identity, invoice in before.items():
        if identity not in identities:
            session.delete(invoice)
        invoice.document_id = None  # given again below, so two never have the same one
    session.flush()

    to_fill: list[tuple[Base, FilledInvoice]] = []
    for position, one in enumerate(filled, start=1):
        invoice = before.get(one.identity) or tables.invoices(
            claim_id=claim.id, identity=list(one.identity)
        )
        values = {"position": position, **one.known}
        if invoice.id not in changed:
            values |= one.details
            to_fill.append((invoice, one))
        for name, value in values.items():
            setattr(invoice, name, value)
        session.add(invoice)
    session.flush()

    ids = [invoice.id for invoice, one in to_fill if one.identity in before]
    session.execute(delete(tables.rows).where(tables.rows.invoice_id.in_(ids)))
    same = {"version": 1, "added": False, "unreadable": {}}
    rows = [
        {**row, **same, "invoice_id": invoice.id, "position": position}
        for invoice, one in to_fill
        for position, row in enumerate(one.rows, start=1)
    ]
    if rows:
        session.execute(insert(tables.rows), rows)


def _changed_by_client(session: Session, tables: Tables, claim: Claim) -> set[int]:
    """Invoices with anything typed, or a row added or left out."""
    invoices, rows = tables.invoices, tables.rows
    of_claim = invoices.claim_id == claim.id
    query = select(rows).join(invoices, invoices.id == rows.invoice_id).where(of_claim)
    sources = session.execute(select(invoices.id, invoices.sources).where(of_claim))
    return {
        row.invoice_id
        for row in session.scalars(query)
        if row.added or Source.TYPED in row.sources.values() or getattr(row, "left_out", False)
    } | {invoice_id for invoice_id, given in sources if Source.TYPED in given.values()}


def forget_changes(session: Session, side: SideName, claim: Claim) -> None:
    """The files have changed, so earlier changes can't be undone one by one any more."""
    session.execute(delete(Change).where(Change.claim_id == claim.id, Change.side == side))
