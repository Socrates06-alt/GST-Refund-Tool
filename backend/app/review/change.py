"""One change by the client: saved with everything that follows from it, and ready for Undo."""

from collections.abc import Collection
from dataclasses import dataclass, field
from typing import ClassVar

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.review.correction import Correction
from app.review.sheet import from_saved, to_saved
from app.review.side import Side
from app.review.store import load_sheet, save_sheet
from app.setup.claims import NotAllowed, get_draft
from app.storage.records import Outdated
from app.storage.tables import Base, Change, Claim, Client


@dataclass
class Changed:
    """What the screen shows afterwards."""

    invoices: set[int]  # to be shown again, with their new values, errors and notes
    saved_in: list[str] = field(default_factory=list)  # such as "master"
    also_filled: int = 0  # other rows filled with the same answer
    row: int | None = None  # the one just added
    joined: bool = False  # it became part of a row that has the same HSN and rate
    correction: Correction | None = None  # to suggest, if the value, rate and tax don't agree


class Work:
    """The invoices taken up for one change. Finish saves them, or nothing if none changed."""

    side: ClassVar[Side]

    def __init__(self, session: Session, client: Client, claim_id: int) -> None:
        self.session, self.client = session, client
        self.claim: Claim = get_draft(session, client, claim_id)
        if self.claim.needs_filling:
            raise NotAllowed
        self._before: dict[int, dict] = {}
        self._sheet: list = []
        self._answers: list[Base] = []
        self._also_filled = 0

    def take(self, ids: Collection[int]) -> list:
        """Takes up saved invoices. One already taken up is given as it is now."""
        new = set(ids) - set(self._before)
        loaded = load_sheet(self.session, self.side.tables, self.claim, new) if new else {}
        for invoice_id, invoice in loaded.items():
            self._before[invoice_id] = to_saved(invoice)
            self._sheet.append(invoice)
        return [invoice for invoice in self._sheet if invoice.id in ids]

    def keep(self, answer: Base) -> None:
        """It was saved in one of the client's lists with this change, so Undo removes it too."""
        self._answers.append(answer)

    def finish(self) -> Changed:
        side, tables = self.side, self.side.tables
        kept = [invoice for invoice in self._sheet if invoice.rows]
        touched = set(self._before)
        clashed = side.clashing(self.session, self.claim, touched)
        save_sheet(self.session, tables, self.claim, kept, touched)
        touched |= {invoice.id for invoice in kept}
        clashed |= side.clashing(self.session, self.claim, touched)
        answers = [
            {"in": self._place(answer), "id": answer.id, "version": answer.version}
            for answer in self._answers
        ]
        self.session.add(
            Change(
                claim_id=self.claim.id,
                side=side.name,
                before=list(self._before.values()),
                added=sorted(touched - set(self._before)),
                answers=answers,
            )
        )
        self.session.flush()
        to_check = touched | clashed
        to_check |= side.with_answers(self.session, self.claim, self._answers)
        to_check |= side.recheck(self.session, self.client, self.claim, to_check)
        saved_in = list(dict.fromkeys(answer["in"] for answer in answers))  # each list once
        return Changed(to_check, saved_in, self._also_filled)

    def _place(self, answer: Base) -> str:
        return next(name for name, table in self.side.saved_in.items() if isinstance(answer, table))


def undo(session: Session, side: Side, client: Client, claim_id: int, change_id: int) -> Changed:
    """Takes back the last change, with what it saved and filled.

    The id is that of the last change on the client's screen, in case someone made another.
    """
    claim = get_draft(session, client, claim_id)
    change = last_change(session, side, claim)
    if change is None or change.id != change_id:
        raise Outdated(change)
    before = [from_saved(side.tables, saved) for saved in change.before]
    side.tables.attach(session, claim, before)
    touched = {invoice.id for invoice in before} | set(change.added)
    affected = touched | side.clashing(session, claim, touched)
    save_sheet(session, side.tables, claim, before, touched)
    taken_back = []
    for answer in change.answers:
        entry = session.get(side.saved_in[answer["in"]], answer["id"])
        if entry and entry.version == answer["version"]:  # not changed since in the client box
            session.delete(entry)
            taken_back.append(entry)
    affected |= side.clashing(session, claim, touched)
    affected |= side.with_answers(session, claim, taken_back)
    session.delete(change)
    session.flush()
    affected |= side.recheck(session, client, claim, affected)
    return Changed(affected - set(change.added))


def last_change(session: Session, side: Side, claim: Claim) -> Change | None:
    mine = Change.claim_id == claim.id, Change.side == side.name
    return session.scalar(select(Change).where(*mine).order_by(Change.id.desc()).limit(1))
