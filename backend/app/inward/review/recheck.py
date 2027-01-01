"""Checks saved invoices, and keeps what was found on each row."""

from collections import defaultdict
from collections.abc import Collection
from datetime import date

from sqlalchemy import and_, func, select
from sqlalchemy.orm import Session, aliased

from app.core.dates import today_in_india
from app.inward.review.check_invoice import Other, check_invoice
from app.inward.review.context import Context
from app.inward.review.sheet import ADDED
from app.inward.review.store import TABLES
from app.inward.rows import Master
from app.review.found import claim_names, save_found
from app.review.store import load_sheet
from app.setup.master import usable_master
from app.storage.tables import Claim, Client, InwardInvoice, InwardRow


def recheck(
    session: Session,
    client: Client,
    claim: Claim,
    ids: Collection[int] | None = None,
    *,
    today: date | None = None,
) -> None:
    """Checks the whole claim, or only these invoices."""
    sheet = load_sheet(session, TABLES, claim, ids)
    suppliers = None if ids is None else {invoice.gstin for invoice in sheet.values()}
    context = make_context(session, client, claim, suppliers, today)
    others = _find_others(session, client, claim, ids)
    save_found(
        session,
        InwardRow,
        (
            (row.id, marks)
            for invoice_id, invoice in sheet.items()
            for row, marks in zip(
                invoice.rows, check_invoice(invoice, others[invoice_id], context), strict=True
            )
        ),
    )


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
    names = claim_names(session, {row.claim_id for row in found} - {claim.id})
    others = defaultdict(list)
    for invoice_id, document_type, on, row_id, claim_id in found:
        others[invoice_id].append(Other(document_type, on, row_id, names.get(claim_id, "")))
    return others


def of_suppliers(session: Session, claim: Claim, gstins: Collection[str]) -> set[int]:
    query = select(InwardInvoice.id).where(
        InwardInvoice.claim_id == claim.id, InwardInvoice.gstin.in_(gstins)
    )
    return set(session.scalars(query))
