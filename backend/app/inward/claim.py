"""Fills a claim's 1A from its saved files, and saves the result."""

from dataclasses import asdict

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from app.core.file_kind import FileKind
from app.core.progress import Tell, tell_no_one
from app.core.side_name import SideName
from app.core.source import Source
from app.inward.fill import Choices, Filled, FilledInvoice, Identity, fill_all
from app.inward.from_2b import DETAIL_SOURCES, TwoBInvoice, is_covered
from app.inward.review.actions import join_added_rows
from app.inward.review.recheck import recheck
from app.inward.review.sheet import ADDED
from app.inward.rows import Master
from app.readers.register import group_items
from app.setup.blocked_credit import list_answers
from app.setup.claims import NotAllowed, get_draft
from app.setup.master import usable_master
from app.setup.upload import check_claim_files
from app.setup.uploaded_rows import list_documents, list_register_items
from app.storage.tables import Change, Claim, Client, InwardInvoice, InwardRow


def fill_claim(session: Session, client: Client, claim_id: int, tell: Tell = tell_no_one) -> Filled:
    """Fills every invoice in the claim's 2Bs. Can be run again after any change of files.

    Invoices the client has changed stay as they are, if they're still in 2B.
    """
    claim = get_draft(session, client, claim_id)
    if not check_claim_files(session, client, claim).ready:
        raise NotAllowed
    before = _by_identity(session, claim)
    choices = {
        identity: Choices(invoice.match_removed, invoice.use_2b)
        for identity, invoice in before.items()
    }
    tell("Filling 1A", 1, 3)
    filled = _fill(session, client, claim, choices)
    tell("Saving the rows", 2, 3)
    _save(session, claim, filled, before)
    claim.needs_filling = False
    session.flush()
    join_added_rows(session, client, claim)
    # The files have changed, so earlier changes can't be undone one by one any more
    session.execute(
        delete(Change).where(Change.claim_id == claim.id, Change.side == SideName.INWARD)
    )
    tell("Checking every row", 3, 3)
    recheck(session, client, claim)
    return filled


def _fill(
    session: Session, client: Client, claim: Claim, choices: dict[Identity, Choices]
) -> Filled:
    invoices = [
        TwoBInvoice.of(document, month)
        for document, month in list_documents(session, claim)
        if is_covered(document)
    ]
    entries, without_gstin = group_items(list_register_items(session, claim, FileKind.REGISTER))
    master = Master(usable_master(session, client))
    answers = {answer.hsn: answer.answer for answer in list_answers(session, client)}
    filled = fill_all(invoices, entries, master, answers, choices)
    return Filled(filled.invoices, (*filled.unused, *without_gstin))


def _by_identity(session: Session, claim: Claim) -> dict[Identity, InwardInvoice]:
    """Without the ones the client added, which aren't in 2B."""
    invoices = session.scalars(
        select(InwardInvoice).where(
            InwardInvoice.claim_id == claim.id, InwardInvoice.identity[0].astext != ADDED
        )
    )
    return {tuple(invoice.identity): invoice for invoice in invoices}


def _save(
    session: Session, claim: Claim, filled: Filled, before: dict[Identity, InwardInvoice]
) -> None:
    changed = _changed_by_client(session, claim, before)
    identities = {one.identity for one in filled.invoices}
    for identity, invoice in before.items():
        if identity not in identities:
            session.delete(invoice)
        invoice.document_id = None  # given again below, so two never have the same one
    session.flush()

    to_fill: list[tuple[InwardInvoice, FilledInvoice]] = []
    for position, one in enumerate(filled.invoices, start=1):
        invoice = before.get(one.identity) or InwardInvoice(
            claim_id=claim.id, identity=list(one.identity)
        )
        invoice.document_id = one.source.document.id
        invoice.position = position
        invoice.match = one.match
        invoice.register_number = one.register_number
        invoice.register_value = one.register_value
        invoice.register_tax = one.register_tax
        invoice.totals = one.totals
        invoice.old_rates = [rate if rate is None else str(rate) for rate in one.old_rates]
        if one.identity not in changed:
            for field, value in asdict(one.details).items():
                setattr(invoice, field, value)
            invoice.sources, invoice.unreadable = dict(DETAIL_SOURCES), {}
            to_fill.append((invoice, one))
        session.add(invoice)
    session.flush()

    added = select(InwardInvoice).where(
        InwardInvoice.claim_id == claim.id, InwardInvoice.identity[0].astext == ADDED
    )
    for place, invoice in enumerate(session.scalars(added.order_by(InwardInvoice.position))):
        invoice.position = len(filled.invoices) + place + 1  # they stay at the end
    session.flush()

    ids = [invoice.id for invoice, one in to_fill if one.identity in before]
    session.execute(delete(InwardRow).where(InwardRow.invoice_id.in_(ids)))
    rows = [
        asdict(row)
        | asdict(eligibility)
        | {
            "invoice_id": invoice.id,
            "position": position,
            "sources": row.sources | eligibility.sources,
            "version": 1,
            "added": False,
            "unreadable": {},
        }
        for invoice, one in to_fill
        for position, (row, eligibility) in enumerate(one.rows, start=1)
    ]
    if rows:
        session.execute(insert(InwardRow), rows)


def _changed_by_client(
    session: Session, claim: Claim, before: dict[Identity, InwardInvoice]
) -> set[Identity]:
    """Invoices with anything typed or a row added, in its details or in any of its rows."""
    rows = session.execute(
        select(InwardRow.invoice_id, InwardRow.sources, InwardRow.added)
        .join(InwardInvoice, InwardInvoice.id == InwardRow.invoice_id)
        .where(InwardInvoice.claim_id == claim.id)
    )
    typed = {
        invoice_id
        for invoice_id, sources, added in rows
        if added or Source.TYPED in sources.values()
    }
    return {
        identity
        for identity, invoice in before.items()
        if invoice.id in typed or Source.TYPED in invoice.sources.values()
    }
