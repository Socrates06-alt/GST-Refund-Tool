"""One change by the client: saved with everything that follows from it, and ready for Undo."""

from collections.abc import Collection
from dataclasses import dataclass, field
from uuid import uuid4

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from app.inward.review.check_details import check_details
from app.inward.review.check_row import check_row
from app.inward.review.edit import Lookups, fill_blanks
from app.inward.review.recheck import clashing, make_context, recheck
from app.inward.review.sheet import ADDED, SheetInvoice, SheetRow, from_saved, to_saved
from app.inward.review.store import attach_documents, load_sheet, save_sheet
from app.inward.rows import Master
from app.lists.blocked_credit import BlockedAnswer, items_to_ask
from app.readers.master import MasterRow
from app.setup.blocked_credit import list_answers, save_answer
from app.setup.claims import NotAllowed, get_draft
from app.setup.master import add_to_master, usable_master
from app.storage.records import Outdated
from app.storage.tables import (
    BlockedCreditAnswer,
    Change,
    Claim,
    Client,
    InwardInvoice,
    InwardRow,
    MasterEntry,
)

SAVED_IN = {"master": MasterEntry, "17(5) list": BlockedCreditAnswer}


@dataclass
class Changed:
    """What the screen shows afterwards."""

    invoices: set[int]  # to be shown again, with their new values, errors and notes
    saved_in: list[str] = field(default_factory=list)  # "master" or "17(5) list"
    also_filled: int = 0  # other rows filled with the same answer
    row: int | None = None  # the one just added
    joined: bool = False  # it became part of a row that has the same HSN, rate and category


class Work:
    """The invoices taken up for one change. Finish saves them, or nothing if none changed."""

    def __init__(self, session: Session, client: Client, claim_id: int) -> None:
        self.session, self.client = session, client
        self.claim: Claim = get_draft(session, client, claim_id)
        if self.claim.needs_filling:
            raise NotAllowed
        self._before: dict[int, dict] = {}
        self._sheet: list[SheetInvoice] = []
        self._answers: list[dict] = []
        self._in_master: set[str] = set()  # suppliers with something new in the master
        self._also_filled = 0

    def take(self, ids: Collection[int]) -> list[SheetInvoice]:
        """Takes up saved invoices. One already taken up is given as it is now."""
        for invoice_id, invoice in load_sheet(
            self.session, self.claim, set(ids) - set(self._before)
        ).items():
            self._before[invoice_id] = to_saved(invoice)
            self._sheet.append(invoice)
        return [invoice for invoice in self._sheet if invoice.id in ids]

    def add(self, row: SheetRow) -> SheetInvoice:
        """A new invoice at the end, for a row the client adds."""
        last = select(func.max(InwardInvoice.position)).where(
            InwardInvoice.claim_id == self.claim.id
        )
        invoice = SheetInvoice(
            identity=[ADDED, uuid4().hex],
            position=(self.session.scalar(last) or 0) + 1,
            rows=[row],
        )
        self._sheet.append(invoice)
        return invoice

    def lookups(self, invoice: SheetInvoice) -> Lookups:
        answers = {a.hsn: a.answer for a in list_answers(self.session, self.client)}
        return Lookups(Master(usable_master(self.session, self.client, [invoice.gstin])), answers)

    def finish(self) -> Changed:
        kept = [invoice for invoice in self._sheet if invoice.rows]
        touched = set(self._before)
        clashed = clashing(self.session, self.claim, touched)
        save_sheet(self.session, self.claim, kept, touched)
        touched |= {invoice.id for invoice in kept}
        clashed |= clashing(self.session, self.claim, touched)
        change = Change(
            claim_id=self.claim.id,
            before=list(self._before.values()),
            added=sorted(touched - set(self._before)),
            answers=self._answers,
        )
        self.session.add(change)
        self.session.flush()
        to_check = touched | clashed
        to_check |= of_suppliers(self.session, self.claim, self._in_master)
        recheck(self.session, self.client, self.claim, to_check)
        return Changed(to_check, [answer["in"] for answer in self._answers], self._also_filled)

    # --- Saving the client's answers ------------------------------------------------------

    def save_answers(self, invoice: SheetInvoice, row: SheetRow) -> None:
        """Saves a new category or 17(5) answer, if the checks find nothing wrong in it.

        Other rows of the same supplier and HSN, or the same HSN, are filled if they're blank.
        """
        if invoice.two_b is None or invoice.left_out:
            return
        context = make_context(self.session, self.client, self.claim, [invoice.gstin])
        marks = [*check_details(invoice, context), *check_row(invoice, row, context)]
        wrong = {mark.field for mark in marks}
        if not wrong & {"gstin", "name", "hsn", "category"}:
            self._save_category(invoice, row, context.master)
        if not wrong & {"hsn", "blocked"}:
            self._save_blocked(invoice, row)

    def _save_category(self, invoice: SheetInvoice, row: SheetRow, master: Master) -> None:
        if master.category(invoice.gstin, row.hsn):
            return  # already there. The row can differ from it
        new = MasterRow(invoice.gstin, invoice.name, row.hsn, row.category)
        self._keep(add_to_master(self.session, self.client, new))
        self._in_master.add(invoice.gstin)
        self._fill_others(InwardInvoice.gstin == invoice.gstin, InwardRow.hsn == row.hsn)

    def _save_blocked(self, invoice: SheetInvoice, row: SheetRow) -> None:
        saved = {answer.hsn for answer in list_answers(self.session, self.client)}
        asked = items_to_ask(row.hsn, invoice.rate_date)
        if row.hsn in saved or not asked or not row.is_typed("blocked"):
            return
        answer = BlockedAnswer(row.blocked)
        self._keep(save_answer(self.session, self.client, row.hsn, answer, found_in=self.claim))
        self._fill_others(InwardRow.hsn == row.hsn)

    def _keep(self, entry: MasterEntry | BlockedCreditAnswer) -> None:
        place = next(name for name, table in SAVED_IN.items() if isinstance(entry, table))
        self._answers.append({"in": place, "id": entry.id, "version": entry.version})

    def fill_from_lists(self) -> int:
        """Fills blank categories and 17(5) answers that the client's lists have by now.

        Gives how many rows. A blank HSN stays, as the item may be another one of that supplier.
        """
        master = Master(usable_master(self.session, self.client))
        answers = {a.hsn: a.answer for a in list_answers(self.session, self.client)}
        query = (
            select(InwardInvoice.id, InwardInvoice.gstin, InwardRow)
            .join(InwardRow, InwardRow.invoice_id == InwardInvoice.id)
            .where(InwardInvoice.claim_id == self.claim.id, InwardRow.hsn != "")
            .where((InwardRow.category == "") | (InwardRow.blocked == ""))
        )
        known = {
            invoice_id
            for invoice_id, gstin, row in self.session.execute(query)
            if (not row.category and master.category(gstin, row.hsn))
            or (not row.blocked and row.hsn in answers)
        }
        lookups = Lookups(master, answers)
        return sum(fill_blanks(invoice, lookups) for invoice in self.take(known))

    def _fill_others(self, *same: ColumnElement[bool]) -> None:
        query = (
            select(InwardInvoice.id)
            .join(InwardRow, InwardRow.invoice_id == InwardInvoice.id)
            .where(InwardInvoice.claim_id == self.claim.id, *same)
            .where((InwardRow.category == "") | (InwardRow.blocked == ""))
        )
        for invoice in self.take(set(self.session.scalars(query))):
            self._also_filled += fill_blanks(invoice, self.lookups(invoice))


def undo(session: Session, client: Client, claim_id: int, change_id: int) -> Changed:
    """Takes back the last change, with what it saved and filled.

    The id is that of the last change on the client's screen, in case someone made another.
    """
    claim = get_draft(session, client, claim_id)
    change = last_change(session, claim)
    if change is None or change.id != change_id:
        raise Outdated(change)
    before = [from_saved(saved) for saved in change.before]
    attach_documents(session, before)
    touched = {invoice.id for invoice in before} | set(change.added)
    affected = touched | clashing(session, claim, touched)
    save_sheet(session, claim, before, touched)
    in_master = set()
    for answer in change.answers:
        entry = session.get(SAVED_IN[answer["in"]], answer["id"])
        if entry and entry.version == answer["version"]:  # not changed since in the client box
            session.delete(entry)
            if isinstance(entry, MasterEntry):
                in_master.add(entry.gstin)
    affected |= clashing(session, claim, touched)
    affected |= of_suppliers(session, claim, in_master)
    session.delete(change)
    session.flush()
    recheck(session, client, claim, affected)
    return Changed(affected - set(change.added))


def last_change(session: Session, claim: Claim) -> Change | None:
    query = select(Change).where(Change.claim_id == claim.id).order_by(Change.id.desc()).limit(1)
    return session.scalar(query)


def of_suppliers(session: Session, claim: Claim, gstins: Collection[str]) -> set[int]:
    """Whether "Choose the HSN" is right for a supplier's rows depends on the master."""
    query = select(InwardInvoice.id).where(
        InwardInvoice.claim_id == claim.id, InwardInvoice.gstin.in_(gstins)
    )
    return set(session.scalars(query))
