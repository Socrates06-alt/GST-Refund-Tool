"""Checks saved invoices, and keeps what was found on each row."""

from collections.abc import Collection
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dates import today_in_india
from app.inward.review.check_invoice import check_invoice
from app.inward.review.context import Context
from app.inward.review.sheet import ADDED
from app.inward.review.store import TABLES
from app.inward.rows import Master
from app.review.found import save_found
from app.review.others import find_others, same_number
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
) -> set[int]:
    """Checks the whole claim, or only these invoices."""
    sheet = load_sheet(session, TABLES, claim, ids)
    suppliers = None if ids is None else {invoice.gstin for invoice in sheet.values()}
    context = make_context(session, client, claim, suppliers, today)
    others = find_others(session, TABLES, client, claim, ids, _may_clash)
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
    return set(sheet)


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
    return same_number(session, TABLES, claim, ids, _same_gstin)


def _same_gstin(mine: type[InwardInvoice], other: type[InwardInvoice]) -> tuple:
    return other.gstin == mine.gstin, mine.gstin != ""


def _may_clash(mine: type[InwardInvoice], other: type[InwardInvoice]) -> tuple:
    """One not in 2B is an error already."""
    return *_same_gstin(mine, other), other.identity[0].astext != ADDED


def of_suppliers(session: Session, claim: Claim, gstins: Collection[str]) -> set[int]:
    query = select(InwardInvoice.id).where(
        InwardInvoice.claim_id == claim.id, InwardInvoice.gstin.in_(gstins)
    )
    return set(session.scalars(query))
