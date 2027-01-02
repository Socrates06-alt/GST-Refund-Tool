"""Fills a claim's 1A from its saved files, and saves the result."""

from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.file_kind import FileKind
from app.core.progress import Tell, tell_no_one
from app.core.side_name import SideName
from app.inward.fill import Choices, Filled, FilledInvoice, fill_all
from app.inward.from_2b import DETAIL_SOURCES, TwoBInvoice, is_covered
from app.inward.review.actions import join_added_rows
from app.inward.review.sheet import ADDED
from app.inward.review.side import INWARD
from app.inward.review.store import TABLES
from app.inward.rows import Master
from app.readers.register import group_items
from app.review.fill import FilledInvoice as ToSave
from app.review.fill import Identity, by_identity, forget_changes, save_filled
from app.review.last_check import check_all
from app.setup.blocked_credit import list_answers
from app.setup.claims import NotAllowed, get_draft
from app.setup.master import usable_master
from app.setup.upload import check_claim_files
from app.setup.uploaded_rows import list_documents, list_register_items
from app.storage.tables import Claim, Client, InwardInvoice


def fill_claim(session: Session, client: Client, claim_id: int, tell: Tell = tell_no_one) -> Filled:
    """Fills every invoice in the claim's 2Bs. Can be run again after any change of files.

    Invoices the client has changed stay as they are, if they're still in 2B.
    """
    claim = get_draft(session, client, claim_id)
    if not check_claim_files(session, client, claim).ready:
        raise NotAllowed
    saved = by_identity(session, TABLES, claim)
    before = {identity: invoice for identity, invoice in saved.items() if identity[0] != ADDED}
    choices = {
        identity: Choices(invoice.match_removed, invoice.use_2b)
        for identity, invoice in before.items()
    }
    tell("Filling 1A", 1, 3)
    filled = _fill(session, client, claim, choices)
    tell("Saving the rows", 2, 3)
    save_filled(session, TABLES, claim, list(map(_to_save, filled.invoices)), before)
    _keep_added_last(session, claim, len(filled.invoices))
    claim.needs_filling = False
    session.flush()
    join_added_rows(session, client, claim)
    forget_changes(session, SideName.INWARD, claim)
    tell("Checking every row", 3, 3)
    check_all(session, INWARD, client, claim)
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


def _to_save(one: FilledInvoice) -> ToSave:
    return ToSave(
        identity=one.identity,
        known={
            "document_id": one.source.document.id,
            "match": one.match,
            "register_number": one.register_number,
            "register_value": one.register_value,
            "register_tax": one.register_tax,
            "totals": one.totals,
            "old_rates": [rate if rate is None else str(rate) for rate in one.old_rates],
        },
        details=asdict(one.details) | {"sources": dict(DETAIL_SOURCES), "unreadable": {}},
        rows=[
            asdict(row) | asdict(eligibility) | {"sources": row.sources | eligibility.sources}
            for row, eligibility in one.rows
        ],
    )


def _keep_added_last(session: Session, claim: Claim, after: int) -> None:
    """Invoices the client added, which aren't in 2B, stay at the end."""
    added = select(InwardInvoice).where(
        InwardInvoice.claim_id == claim.id, InwardInvoice.identity[0].astext == ADDED
    )
    for place, invoice in enumerate(session.scalars(added.order_by(InwardInvoice.position))):
        invoice.position = after + place + 1
    session.flush()
