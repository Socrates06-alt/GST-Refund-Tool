"""Screen 4, Review. Both sides of 1A have the same requests, each at its own address."""

from collections.abc import Iterable, Mapping, Sequence
from functools import partial
from types import ModuleType
from typing import Annotated

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.core.explain import explain
from app.core.money import write_amount, write_rate
from app.inward.review import actions as inward_actions
from app.inward.review.columns import OPTIONS as INWARD_OPTIONS
from app.inward.review.side import INWARD
from app.outward.review import actions as outward_actions
from app.outward.review.columns import OPTIONS as OUTWARD_OPTIONS
from app.outward.review.side import OUTWARD
from app.review.cells import NotAnOption, write_cell
from app.review.change import Changed, undo
from app.review.correction import Correction, Part
from app.review.listing import PAGE, Filter, Kind, Page, Shown, list_rows, open_review
from app.review.marks import Choice
from app.review.side import NO_ROW, Side
from app.storage.tables import Client
from app.web.needs import Box
from app.web.shapes import Seen


class ColumnShape(BaseModel):
    column: str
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
    suggested: str = ""  # the option that's likely to be right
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
    alone: bool  # B2C-Small: each row is left out alone, and its details can't be changed
    added: bool
    cells: dict[str, str]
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
    suggestions: int = 0  # how many there are to accept or to pick
    to_correct: list[str] = []  # the columns needed to correct these rows. Only under Errors
    to_leave_out: int = 0  # invoices that can be left out together, with the statuses picked


class CorrectionShape(BaseModel):
    """What to change too, so that the value, rate and tax agree."""

    row_id: int
    part: Part
    now: str
    new: str
    rate: str  # the one the tax is worked out at, or the new one
    cells: list[str]  # those it fills


class ChangedShape(PageShape):
    """The rows to show again. Rows that are gone, or have moved, need the page again."""

    invoices: list[int]
    saved_in: list[str]
    also_filled: int
    row: int | None  # the one just added
    joined: bool  # with a row that has the same HSN, rate and category
    correction: CorrectionShape | None  # only a suggestion, after a cell is changed


class Rechecked(BaseModel):
    filled: int  # rows, from the master and the 17(5) list


class Typed(Seen):
    column: str
    typed: str


class NewRow(BaseModel):
    """`cells` is what the client typed. The invoice is the one they had clicked, if any."""

    cells: dict[str, str]
    invoice_id: int | None = None


class TriedRow(BaseModel):
    """What the row would have. Blank until its invoice is found in 2B."""

    invoice: str = ""  # in words, to see it's the right one
    cells: dict[str, str] = {}


class LeaveOut(Seen):
    out: bool


class LeaveOutAll(BaseModel):
    """What's picked and typed above the sheet, and how many invoices it finds."""

    statuses: list[str]
    search: str = ""
    count: int


class SplitItem(BaseModel):
    """What the client enters for one of the two items."""

    rate: str = ""
    hsn: str = ""
    category: str = ""


class Split(Seen):
    items: tuple[SplitItem, SplitItem]  # the lower rate first


class TriedSplitShape(BaseModel):
    """What the two rows would have. Their amounts are blank until both rates are picked."""

    rates: tuple[list[str], list[str]]  # to pick from, for each item
    hsns: list[OptionShape]
    rows: list[dict[str, str]]
    total: dict[str, str]  # 2B's


class Picked(Seen):
    choice: Choice
    option: str = ""  # the one picked, if the choice has several
    row_id: int | None = None  # the row it was picked on


class HsnOffer(BaseModel):
    """A suggestion on the outward side, and every document it fills."""

    model_config = ConfigDict(from_attributes=True)

    key: str
    item: str
    document_type: str
    buyer: str
    hsns: list[str]
    why: str
    numbers: list[str]


class CategoryOffer(BaseModel):
    """One on the inward side, for a supplier and HSN."""

    model_config = ConfigDict(from_attributes=True)

    key: str
    supplier: str
    hsn: str
    category: str
    why: str
    numbers: list[str]


class Accepted(BaseModel):
    picked: dict[str, str]  # the HSN or the category for each offer, by its key


class AcceptCorrection(Seen):
    part: Part


class Undo(BaseModel):
    change: int


def _text(record: object, name: str) -> str:
    return record.unreadable.get(name) or write_cell(name, getattr(record, name))


def _marks(marks: list[dict], cells: dict[str, str]) -> list[dict]:
    return [
        {"why": explain(mark["name"], cells.get(mark.get("field"), ""))} | mark for mark in marks
    ]


def _row(side: Side, shown: Shown) -> RowShape:
    cells = {
        name: _text(shown.invoice if name in side.details else shown.row, name)
        for name in side.columns
    }
    return RowShape(
        id=shown.row.id,
        version=shown.row.version,
        invoice_id=shown.invoice.id,
        invoice_version=shown.invoice.version,
        serial=shown.serial,
        invoice_rows=shown.invoice_rows,
        status=shown.status,
        more=shown.more,
        left_out=shown.left_out,
        alone=shown.alone,
        added=shown.row.added,
        cells=cells,
        errors=_marks(shown.errors, cells),
        notes=_marks(shown.notes, cells),
        choices=shown.choices,
    )


def _page(side: Side, page: Page) -> dict:
    return {
        "rows": [_row(side, shown) for shown in page.rows],
        "found": page.found,
        "counts": page.counts,
        "statuses": page.statuses,
        "last_change": page.last_change,
        "suggestions": page.suggestions,
        "to_correct": page.to_correct,
        "to_leave_out": page.to_leave_out,
    }


def _tried_split(made: inward_actions.TriedSplit) -> TriedSplitShape:
    whole = made.invoice.two_b.amounts
    shown = [name for name in ("value", "igst", "cgst", "sgst") if getattr(whole, name)]
    return TriedSplitShape(
        rates=tuple(
            [write_rate(rate) for rate in each] for each in (made.rates.lower, made.rates.higher)
        ),
        hsns=[OptionShape(value=one.value, category=one.category) for one in made.hsns],
        rows=[
            {name: _text(row, name) for name in ("rate", "hsn", "category", *shown)}
            for row in made.invoice.rows
        ],
        total={name: write_cell(name, getattr(whole, name)) for name in shown},
    )


def _correction(found: Correction | None) -> CorrectionShape | None:
    if found is None:
        return None
    write = write_rate if found.part is Part.RATE else write_amount
    return CorrectionShape(
        row_id=found.row_id,
        part=found.part,
        now=write(found.now),
        new=write(found.new),
        rate=write_rate(found.rate),
        cells=[name for name, value in found.cells.items() if value is not None],
    )


def _changed(
    side: Side, session: Session, client: Client, claim_id: int, changed: Changed | None
) -> ChangedShape:
    changed = changed or Changed(set())  # what was typed was already there
    page = list_rows(session, side, client, claim_id, of=changed.invoices, limit=None)
    return ChangedShape(
        **_page(side, page),
        invoices=sorted(changed.invoices),
        saved_in=changed.saved_in,
        also_filled=changed.also_filled,
        row=changed.row,
        joined=changed.joined,
        correction=_correction(changed.correction),
    )


def _check_columns(side: Side, names: Iterable[str]) -> None:
    if unknown := set(names) - set(side.columns):
        raise NotAnOption(f"not a column: {', '.join(sorted(unknown))}")


def make_router(
    side: Side,
    actions: ModuleType,
    options: Mapping[str, tuple[str, ...]],
    offer_shape: type[BaseModel],
) -> APIRouter:
    """The actions are what the client can do on this side, with the same names on both."""
    router = APIRouter()
    after = partial(_changed, side)

    @router.get("/columns")
    def columns() -> list[ColumnShape]:
        """The columns of 1A, in order."""
        return [
            ColumnShape(
                column=column,
                name=name,
                options=options.get(column, ()),
                of_invoice=column in side.details,
            )
            for column, name in side.columns.items()
        ]

    @router.post("/open")
    def check_again(box: Box, claim_id: int, only: Filter = Filter.ALL) -> PageShape:
        """The first rows, when the screen opens. The master may have changed since."""
        with box() as (session, client):
            open_review(session, side, client, claim_id)
            page = list_rows(session, side, client, claim_id, only=only)
            return PageShape(**_page(side, page))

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
        keep: Annotated[Sequence[int], Query(max_length=1000)] = (),
        start: int = Query(0, ge=0),
        limit: int = Query(PAGE, ge=1, le=1000),
    ) -> PageShape:
        with box() as (session, client):
            page = list_rows(
                session,
                side,
                client,
                claim_id,
                only=only,
                statuses=status,
                search=search,
                keep=keep,
                start=start,
                limit=limit,
            )
            return PageShape(**_page(side, page))

    @router.patch("/rows/{row_id}")
    def change(box: Box, claim_id: int, row_id: int, cell: Typed) -> ChangedShape:
        _check_columns(side, [cell.column])
        with box() as (session, client):
            changed = actions.change_cell(
                session, client, claim_id, row_id, cell.seen, cell.column, cell.typed
            )
            return after(session, client, claim_id, changed)

    @router.post("/rows/{row_id}/correction")
    def accept_correction(
        box: Box, claim_id: int, row_id: int, accepted: AcceptCorrection
    ) -> ChangedShape:
        with box() as (session, client):
            changed = actions.accept_correction(
                session, client, claim_id, row_id, accepted.seen, accepted.part
            )
            return after(session, client, claim_id, changed)

    @router.post("/rows", status_code=201)
    def add_row(box: Box, claim_id: int, new: NewRow) -> ChangedShape:
        _check_columns(side, new.cells)
        with box() as (session, client):
            changed = actions.add_row(session, client, claim_id, new.cells, new.invoice_id)
            return after(session, client, claim_id, changed)

    @router.post("/rows/try")
    def try_row(box: Box, claim_id: int, new: NewRow) -> TriedRow:
        """Fills what it can from what's typed so far. Nothing is saved."""
        _check_columns(side, new.cells)
        with box() as (session, client):
            made = actions.try_row(session, client, claim_id, new.cells, new.invoice_id)
            if made is None:
                return TriedRow()
            invoice, row = made
            words = (invoice.name, invoice.document_type, write_cell("date", invoice.date))
            return TriedRow(
                invoice=", ".join(filter(None, words)),
                cells={name: _text(row, name) for name in side.columns if name not in side.details},
            )

    @router.delete("/rows/{row_id}")
    def remove_row(box: Box, claim_id: int, row_id: int, seen: int) -> ChangedShape:
        with box() as (session, client):
            changed = actions.remove_row(session, client, claim_id, row_id, seen)
            return after(session, client, claim_id, changed)

    @router.post("/left-out")
    def leave_out_all(box: Box, claim_id: int, wanted: LeaveOutAll) -> ChangedShape:
        with box() as (session, client):
            changed = actions.leave_out_all(
                session, client, claim_id, wanted.statuses, wanted.search, wanted.count
            )
            return after(session, client, claim_id, changed)

    @router.post("/invoices/{invoice_id}/left-out")
    def leave_out(box: Box, claim_id: int, invoice_id: int, invoice: LeaveOut) -> ChangedShape:
        with box() as (session, client):
            changed = actions.leave_out(
                session, client, claim_id, invoice_id, invoice.seen, out=invoice.out
            )
            return after(session, client, claim_id, changed)

    @router.post("/invoices/{invoice_id}/choice")
    def choose(box: Box, claim_id: int, invoice_id: int, picked: Picked) -> ChangedShape:
        with box() as (session, client):
            changed = actions.choose(
                session,
                client,
                claim_id,
                invoice_id,
                picked.seen,
                picked.choice,
                picked.option,
                picked.row_id,
            )
            return after(session, client, claim_id, changed)

    @router.post("/undo")
    def undo_last(box: Box, claim_id: int, last: Undo) -> ChangedShape:
        with box() as (session, client):
            changed = undo(session, side, client, claim_id, last.change)
            return after(session, client, claim_id, changed)

    @router.get("/suggestions")
    def suggestions(box: Box, claim_id: int) -> list[offer_shape]:
        with box() as (session, client):
            return actions.list_offers(session, client, claim_id)

    @router.post("/suggestions")
    def use_suggestions(box: Box, claim_id: int, accepted: Accepted) -> ChangedShape:
        """Accepts those picked, as one change."""
        with box() as (session, client):
            changed = actions.use_suggestions(session, client, claim_id, accepted.picked)
            return after(session, client, claim_id, changed)

    if side is INWARD:

        @router.post("/invoices/{invoice_id}/split/try")
        def try_split(box: Box, claim_id: int, invoice_id: int, new: Split) -> TriedSplitShape:
            """Fills what it can from what's picked so far. Nothing is saved."""
            items = [item.model_dump() for item in new.items]
            with box() as (session, client):
                made = actions.try_split(session, client, claim_id, invoice_id, new.seen, items)
                return _tried_split(made)

        @router.post("/invoices/{invoice_id}/split")
        def split(box: Box, claim_id: int, invoice_id: int, new: Split) -> ChangedShape:
            """Only in the inward sheet, as GSTR-1 has the value of each rate."""
            items = [item.model_dump() for item in new.items]
            with box() as (session, client):
                changed = actions.split(session, client, claim_id, invoice_id, new.seen, items)
                return after(session, client, claim_id, changed)

    if side.alone is not NO_ROW:

        @router.post("/rows/{row_id}/left-out")
        def leave_out_row(box: Box, claim_id: int, row_id: int, row: LeaveOut) -> ChangedShape:
            """Only in B2C-Small, which has no invoices."""
            with box() as (session, client):
                changed = actions.leave_out_row(
                    session, client, claim_id, row_id, row.seen, out=row.out
                )
                return after(session, client, claim_id, changed)

    return router


inward = make_router(INWARD, inward_actions, INWARD_OPTIONS, CategoryOffer)
outward = make_router(OUTWARD, outward_actions, OUTWARD_OPTIONS, HsnOffer)
