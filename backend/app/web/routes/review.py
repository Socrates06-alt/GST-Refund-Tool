"""Screen 4, Review."""

from collections.abc import Sequence
from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.core.explain import explain
from app.inward.review import actions
from app.inward.review.columns import COLUMNS, DETAILS, OPTIONS, write_cell
from app.inward.review.sheet import SheetRow
from app.inward.review.side import INWARD
from app.review.change import Changed, undo
from app.review.listing import PAGE, Filter, Kind, Shown, list_rows, open_review
from app.review.marks import Choice
from app.storage.tables import Client, InwardInvoice, InwardRow
from app.web.needs import Box
from app.web.shapes import Seen

router = APIRouter()

Column = StrEnum("Column", {name: name for name in COLUMNS})


class ColumnShape(BaseModel):
    column: Column
    name: str
    options: tuple[str, ...]  # of its dropdown, if it has one
    of_invoice: bool  # the same on every row of the invoice


class OptionShape(BaseModel):
    value: str
    category: str


class MarkShape(BaseModel):
    """An error or a grey note."""

    name: str
    line: str
    why: str  # what it means
    field: str = ""
    choices: list[Choice] = []
    options: list[OptionShape] = []
    pick: Choice | None = None  # what picking an option does. Otherwise it's typed in the cell


class RowShape(BaseModel):
    """A cell of the invoice is changed with the invoice's version, and others with the row's."""

    id: int
    version: int
    invoice_id: int
    invoice_version: int
    serial: int
    invoice_rows: int  # how many rows its invoice has
    status: str
    more: int
    left_out: bool
    added: bool
    cells: dict[Column, str]
    errors: list[MarkShape]
    notes: list[MarkShape]
    choices: list[Choice]


class StatusShape(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    kind: Kind
    count: int


class PageShape(BaseModel):
    rows: list[RowShape]
    found: int
    counts: dict[Filter, int]
    statuses: dict[Filter, list[StatusShape]]
    last_change: int | None  # to undo
    to_correct: list[Column] = []  # the columns needed to correct these rows. Only under Errors


class ChangedShape(PageShape):
    """The rows to show again. Rows that are gone, or have moved, need the page again."""

    invoices: list[int]
    saved_in: list[str]
    also_filled: int
    row: int | None  # the one just added
    joined: bool  # with a row that has the same HSN, rate and category


class Rechecked(BaseModel):
    filled: int  # rows, from the master and the 17(5) list


class Typed(Seen):
    column: Column
    typed: str


class NewRow(BaseModel):
    """`cells` is what the client typed. The invoice is the one they had clicked, if any."""

    cells: dict[Column, str]
    invoice_id: int | None = None


class TriedRow(BaseModel):
    """What the row would have. Blank until its invoice is found in 2B."""

    invoice: str = ""  # in words, to see it's the right one
    cells: dict[Column, str] = {}


class LeaveOut(Seen):
    out: bool


class Picked(Seen):
    choice: Choice
    option: str = ""  # the one picked, if the choice has several


class Undo(BaseModel):
    change: int


def _cell(shown: Shown, name: str) -> str:
    return _text(shown.invoice if name in DETAILS else shown.row, name)


def _text(record: InwardInvoice | InwardRow | SheetRow, name: str) -> str:
    return record.unreadable.get(name) or write_cell(name, getattr(record, name))


def _marks(marks: list[dict], cells: dict[str, str]) -> list[dict]:
    return [
        {"why": explain(mark["name"], cells.get(mark.get("field"), ""))} | mark for mark in marks
    ]


def _row(shown: Shown) -> RowShape:
    cells = {name: _cell(shown, name) for name in COLUMNS}
    return RowShape(
        id=shown.row.id,
        version=shown.row.version,
        invoice_id=shown.invoice.id,
        invoice_version=shown.invoice.version,
        serial=shown.serial,
        invoice_rows=shown.invoice_rows,
        status=shown.status,
        more=shown.more,
        left_out=shown.invoice.left_out,
        added=shown.row.added,
        cells=cells,
        errors=_marks(shown.errors, cells),
        notes=_marks(shown.notes, cells),
        choices=shown.choices,
    )


def _changed(
    session: Session, client: Client, claim_id: int, changed: Changed | None
) -> ChangedShape:
    changed = changed or Changed(set())  # what was typed was already there
    page = list_rows(session, INWARD, client, claim_id, of=changed.invoices, limit=None)
    return ChangedShape(
        rows=map(_row, page.rows),
        found=page.found,
        counts=page.counts,
        statuses=page.statuses,
        last_change=page.last_change,
        invoices=sorted(changed.invoices),
        saved_in=changed.saved_in,
        also_filled=changed.also_filled,
        row=changed.row,
        joined=changed.joined,
    )


@router.get("/columns")
def columns() -> list[ColumnShape]:
    """The columns of 1A, in order."""
    return [
        ColumnShape(
            column=column, name=name, options=OPTIONS.get(column, ()), of_invoice=column in DETAILS
        )
        for column, name in COLUMNS.items()
    ]


@router.post("/open", status_code=204)
def check_again(box: Box, claim_id: int) -> None:
    """When the screen opens, as the master may have changed since."""
    with box() as (session, client):
        open_review(session, INWARD, client, claim_id)


@router.post("/recheck")
def recheck_all(box: Box, claim_id: int) -> Rechecked:
    with box() as (session, client):
        return Rechecked(filled=actions.recheck_all(session, client, claim_id))


@router.get("/rows")
def show(
    box: Box,
    claim_id: int,
    only: Filter = Filter.ALL,
    status: Annotated[Sequence[str], Query()] = (),
    search: str = "",
    start: int = Query(0, ge=0),
    limit: int = Query(PAGE, ge=1, le=1000),
) -> PageShape:
    with box() as (session, client):
        page = list_rows(
            session,
            INWARD,
            client,
            claim_id,
            only=only,
            statuses=status,
            search=search,
            start=start,
            limit=limit,
        )
        return PageShape(
            rows=map(_row, page.rows),
            found=page.found,
            counts=page.counts,
            statuses=page.statuses,
            last_change=page.last_change,
            to_correct=page.to_correct,
        )


@router.patch("/rows/{row_id}")
def change(box: Box, claim_id: int, row_id: int, cell: Typed) -> ChangedShape:
    with box() as (session, client):
        changed = actions.change_cell(
            session, client, claim_id, row_id, cell.seen, cell.column.value, cell.typed
        )
        return _changed(session, client, claim_id, changed)


@router.post("/rows", status_code=201)
def add_row(box: Box, claim_id: int, new: NewRow) -> ChangedShape:
    with box() as (session, client):
        changed = actions.add_row(session, client, claim_id, new.cells, new.invoice_id)
        return _changed(session, client, claim_id, changed)


@router.post("/rows/try")
def try_row(box: Box, claim_id: int, new: NewRow) -> TriedRow:
    """Fills what it can from what's typed so far. Nothing is saved."""
    with box() as (session, client):
        made = actions.try_row(session, client, claim_id, new.cells, new.invoice_id)
        if made is None:
            return TriedRow()
        invoice, row = made
        words = (invoice.name, invoice.document_type, write_cell("date", invoice.date))
        return TriedRow(
            invoice=", ".join(filter(None, words)),
            cells={name: _text(row, name) for name in COLUMNS if name not in DETAILS},
        )


@router.delete("/rows/{row_id}")
def remove_row(box: Box, claim_id: int, row_id: int, seen: int) -> ChangedShape:
    with box() as (session, client):
        changed = actions.remove_row(session, client, claim_id, row_id, seen)
        return _changed(session, client, claim_id, changed)


@router.post("/invoices/{invoice_id}/left-out")
def leave_out(box: Box, claim_id: int, invoice_id: int, invoice: LeaveOut) -> ChangedShape:
    with box() as (session, client):
        changed = actions.leave_out(
            session, client, claim_id, invoice_id, invoice.seen, out=invoice.out
        )
        return _changed(session, client, claim_id, changed)


@router.post("/invoices/{invoice_id}/choice")
def choose(box: Box, claim_id: int, invoice_id: int, picked: Picked) -> ChangedShape:
    with box() as (session, client):
        changed = actions.choose(
            session, client, claim_id, invoice_id, picked.seen, picked.choice, picked.option
        )
        return _changed(session, client, claim_id, changed)


@router.post("/undo")
def undo_last(box: Box, claim_id: int, last: Undo) -> ChangedShape:
    with box() as (session, client):
        changed = undo(session, INWARD, client, claim_id, last.change)
        return _changed(session, client, claim_id, changed)
