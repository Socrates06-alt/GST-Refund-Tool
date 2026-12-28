"""Checks saved invoices, and keeps what was found on each row."""

from collections import defaultdict
from collections.abc import Collection
from dataclasses import asdict
from datetime import date

from sqlalchemy import and_, bindparam, func, select, update
from sqlalchemy.orm import Session, aliased

from app.core.dates import today_in_india
from app.inward.review.check_invoice import Other, check_invoice
from app.inward.review.context import Context
from app.inward.review.sheet import ADDED
from app.inward.review.store import load_sheet
from app.inward.rows import Master
from app.setup.master import usable_master
from app.storage.tables import Claim, ClaimMonth, Client, InwardInvoice, InwardRow


def recheck(
    session: Session,
    client: Client,
    claim: Claim,
    ids: Collection[int] | None = None,
    *,
    today: date | None = None,
) -> None:
    """Checks the whole claim, or only these invoices."""
    sheet = load_sheet(session, claim, ids)
    suppliers = None if ids is None else {invoice.gstin for invoice in sheet.values()}
    context = make_context(session, client, claim, suppliers, today)
    others = _find_others(session, client, claim, ids)
    found = {
        row.id: {
            "errors": [_to_saved(mark) for mark in marks.errors],
            "notes": [_to_saved(mark) for mark in marks.notes],
        }
        for invoice_id, invoice in sheet.items()
        for row, marks in zip(
            invoice.rows, check_invoice(invoice, others[invoice_id], context), strict=True
        )
    }
    _save(session, found)


def make_context(
    session: Session,
    client: Client,
    claim: Claim,
    suppliers: Collection[str] | None = None,
    today: date | None = None,
) -> Context:
    return Context(
        client_gstin=client.gstin,
        last_month=claim.last,
        today=today or today_in_india(),
        master=Master(usable_master(session, client, suppliers)),
    )


def clashing(session: Session, claim: Claim, ids: Collection[int]) -> set[int]:
    """The claim's other invoices with the same GSTIN and number as one of these."""
    mine, other = aliased(InwardInvoice), aliased(InwardInvoice)
    query = select(other.id).where(
        *_same_number(mine, other), mine.id.in_(ids), other.claim_id == claim.id
    )
    return set(session.scalars(query))


def _same_number(mine: type[InwardInvoice], other: type[InwardInvoice]) -> tuple:
    return (
        other.id != mine.id,
        other.gstin == mine.gstin,
        func.upper(other.number) == func.upper(mine.number),
        mine.gstin != "",
        mine.number != "",
    )


def _find_others(
    session: Session, client: Client, claim: Claim, ids: Collection[int] | None
) -> dict[int, list[Other]]:
    """For each invoice, those with the same GSTIN and number, in any claim of this client."""
    mine, other = aliased(InwardInvoice), aliased(InwardInvoice)
    first_row = (
        select(InwardRow.id)
        .where(InwardRow.invoice_id == other.id)
        .order_by(InwardRow.position)
        .limit(1)
        .scalar_subquery()
    )
    query = (
        select(mine.id, other.document_type, other.date, first_row, other.claim_id)
        .select_from(mine)
        .join(other, and_(*_same_number(mine, other)))
        .join(Claim, Claim.id == other.claim_id)
        .where(
            mine.claim_id == claim.id,
            Claim.client_id == client.id,
            ~other.left_out,
            other.identity[0].astext != ADDED,  # not in 2B, so it's an error already
        )
        .order_by(mine.id, other.claim_id != claim.id, other.claim_id, other.position)
    )
    if ids is not None:
        query = query.where(mine.id.in_(ids))
    found = session.execute(query).all()
    names = _claim_names(session, {row.claim_id for row in found} - {claim.id})
    others = defaultdict(list)
    for invoice_id, document_type, on, row_id, claim_id in found:
        others[invoice_id].append(Other(document_type, on, row_id, names.get(claim_id, "")))
    return others


def _claim_names(session: Session, ids: Collection[int]) -> dict[int, str]:
    """Such as "February 2025", or "January 2025 to March 2025"."""
    if not ids:
        return {}
    months = defaultdict(list)
    query = select(ClaimMonth).where(ClaimMonth.claim_id.in_(ids)).order_by(ClaimMonth.month)
    for month in session.scalars(query):
        months[month.claim_id].append(str(month.month))
    return {
        claim_id: " to ".join(dict.fromkeys((names[0], names[-1])))
        for claim_id, names in months.items()
    }


def _to_saved(mark: object) -> dict:
    """Only what's filled, as most marks need just a name, a line and a cell."""
    return {name: value for name, value in asdict(mark).items() if value}


def _save(session: Session, found: dict[int, dict]) -> None:
    """Only the rows where something changed. The version of a row stays the same."""
    table = InwardRow.__table__
    query = select(table.c.id, table.c.errors, table.c.notes).where(table.c.id.in_(found))
    changed = [
        {"row": row.id, **found[row.id]}
        for row in session.execute(query)
        if (row.errors, row.notes) != (found[row.id]["errors"], found[row.id]["notes"])
    ]
    if changed:
        statement = update(table).where(table.c.id == bindparam("row"))
        session.connection().execute(
            statement.values(errors=bindparam("errors"), notes=bindparam("notes")), changed
        )
