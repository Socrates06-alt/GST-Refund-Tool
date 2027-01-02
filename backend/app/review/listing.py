"""The sheet as it's shown: rows with their Sr. No. and status, filters, search and counts."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy import ColumnElement, Select, and_, func, literal, or_, select, true, union_all
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

from app.core.text import clean_text
from app.review.change import last_change
from app.review.last_check import check_if_changed
from app.review.marks import LEAVE_OUT_TOGETHER, ROW, Choice
from app.review.side import Side
from app.review.to_correct import columns_to_correct
from app.setup.claims import get_draft
from app.storage.records import get_own
from app.storage.tables import Base, Claim, Client

PAGE = 200


class Filter(StrEnum):
    ALL = "All"
    ERRORS = "Errors"
    READY = "Ready"


class Kind(StrEnum):
    """Of a status, in the order they're listed."""

    ERROR = "Error"
    READY = "Ready"
    NOTE = "Note"
    LEFT_OUT = "Left out"


@dataclass(frozen=True)
class StatusCount:
    """A status that some rows have, whether it comes first in them or not."""

    name: str
    kind: Kind
    count: int


@dataclass(frozen=True)
class Shown:
    """One row of the sheet."""

    serial: int
    invoice_rows: int  # how many rows its invoice has
    status: str
    more: int  # how many errors and notes come after the one in Status
    left_out: bool
    alone: bool  # its row is left out alone, and its details can't be changed
    invoice: Base
    row: Base
    errors: list[dict]
    notes: list[dict]
    choices: tuple[Choice, ...]  # for the whole row or invoice, below the errors and notes


@dataclass(frozen=True)
class Page:
    rows: list[Shown]
    found: int  # with this filter and search, on all pages
    counts: dict[Filter, int]
    statuses: dict[Filter, list[StatusCount]]  # those that can be picked under each filter
    last_change: int | None  # to undo
    suggestions: int  # how many there are to accept or to pick
    to_correct: list[str]  # the columns needed to correct these rows. Only under Errors
    to_leave_out: int = 0  # invoices that can be left out together, with these statuses


class _Conditions:
    """The ones every filter and count is made of."""

    def __init__(self, side: Side) -> None:
        rows = side.tables.rows
        self.left_out, self.marks = side.left_out, (rows.errors, rows.notes)
        self.has_errors = func.jsonb_array_length(rows.errors) > 0
        has_notes = func.jsonb_array_length(rows.notes) > 0
        self.nothing = (~side.left_out, ~self.has_errors, ~has_notes)
        self.of_filter: dict[Filter, tuple[ColumnElement[bool], ...]] = {
            Filter.ALL: (),
            Filter.ERRORS: (~side.left_out, self.has_errors),
            Filter.READY: (~side.left_out, ~self.has_errors),
        }

    def has_any(self, statuses: Sequence[str]) -> Sequence[ColumnElement[bool]]:
        return (or_(*map(self._has, statuses)),) if statuses else ()

    def _has(self, status: str) -> ColumnElement[bool]:
        if status == Kind.READY:
            return and_(*self.nothing)
        if status == Kind.LEFT_OUT:
            return self.left_out
        has = [marks.contains([{key: status}]) for marks in self.marks for key in ("name", "group")]
        return and_(~self.left_out, or_(*has))


def open_review(session: Session, side: Side, client: Client, claim_id: int) -> None:
    """Checks the rows again if anything has changed since, such as the master or another claim."""
    check_if_changed(session, side, client, get_draft(session, client, claim_id))


def list_rows(
    session: Session,
    side: Side,
    client: Client,
    claim_id: int,
    *,
    only: Filter = Filter.ALL,
    statuses: Sequence[str] = (),
    search: str = "",
    keep: Collection[int] = (),
    start: int = 0,
    limit: int | None = PAGE,
    of: Collection[int] | None = None,
) -> Page:
    """One page of the sheet, or only the rows of some invoices, such as after a change.

    The rows to keep are shown whatever the filter and search are.
    """
    claim = get_own(session, Claim, client.id, claim_id)
    invoices, its_rows = side.tables.invoices, side.tables.rows
    conditions = _Conditions(side)
    # Rows are numbered over the whole claim, whatever is filtered
    order = (invoices.position, its_rows.position)
    numbered = (
        select(
            its_rows.id,
            func.row_number().over(order_by=order).label("serial"),
            func.count().over(partition_by=its_rows.invoice_id).label("invoice_rows"),
        )
        .join(invoices, invoices.id == its_rows.invoice_id)
        .where(invoices.claim_id == claim.id)
        .subquery()
    )
    wanted = (*conditions.of_filter[only], *conditions.has_any(statuses), *_matches(side, search))
    if keep and wanted:
        wanted = (or_(and_(*wanted), its_rows.id.in_(keep)),)
    query = (
        select(
            its_rows,
            invoices,
            numbered.c.serial,
            numbered.c.invoice_rows,
            side.left_out.label("left_out"),
            side.alone.label("alone"),
        )
        .join(invoices, invoices.id == its_rows.invoice_id)
        .join(numbered, numbered.c.id == its_rows.id)
        .where(*wanted)
    )
    if of is not None:
        query = query.where(invoices.id.in_(of))
    found = session.scalar(select(func.count()).select_from(query.subquery()))
    page = session.execute(
        query.order_by(numbered.c.serial)
        .offset(start)
        .limit(limit)
        .execution_options(populate_existing=True)
    ).all()
    others = {
        mark["other_row"]
        for row, *_ in page
        for mark in (*row.errors, *row.notes)
        if "other_row" in mark
    }
    serials = dict(
        session.execute(
            select(numbered.c.id, numbered.c.serial).where(numbered.c.id.in_(others))
        ).all()
    )
    rows = [_show(*one, serials) for one in page]
    change = last_change(session, side, claim)
    return Page(
        rows,
        found,
        count_rows(session, side, claim),
        count_statuses(session, side, claim),
        change and change.id,
        side.count_suggested(session, claim),
        columns_to_correct(session, side, claim, wanted) if only is Filter.ERRORS else [],
        len(find_to_leave_out(session, side, claim, statuses, search)),
    )


def find_to_leave_out(
    session: Session, side: Side, claim: Claim, statuses: Sequence[str], search: str
) -> set[int]:
    """The invoices with any of these errors, if each is one that leaving out can answer."""
    if not statuses or not LEAVE_OUT_TOGETHER.issuperset(statuses):
        return set()
    invoices, its_rows = side.tables.invoices, side.tables.rows
    query = (
        select(invoices.id)
        .join(its_rows, its_rows.invoice_id == invoices.id)
        .where(invoices.claim_id == claim.id, ~side.alone)
        .where(*_Conditions(side).has_any(statuses), *_matches(side, search))
    )
    return set(session.scalars(query))


def count_rows(session: Session, side: Side, claim: Claim) -> dict[Filter, int]:
    invoices, rows, wanted_by = side.tables.invoices, side.tables.rows, _Conditions(side).of_filter
    query = (
        select(*(func.count().filter(*wanted) if wanted else func.count()
                 for wanted in wanted_by.values()))
        .select_from(rows)
        .join(invoices, invoices.id == rows.invoice_id)
        .where(invoices.claim_id == claim.id)
    )  # fmt: skip
    return dict(zip(wanted_by, session.execute(query).one(), strict=True))


def count_statuses(session: Session, side: Side, claim: Claim) -> dict[Filter, list[StatusCount]]:
    """How many rows have each status, those with the most first. Only what the claim has."""
    invoices, its_rows, conditions = side.tables.invoices, side.tables.rows, _Conditions(side)

    def rows(kind: Kind, name: ColumnElement[str]) -> Select:
        is_ready = (~conditions.has_errors).label("is_ready")
        return (
            select(its_rows.id, is_ready, literal(kind.value).label("kind"), name.label("name"))
            .join(invoices, invoices.id == its_rows.invoice_id)
            .where(invoices.claim_id == claim.id)
        )

    def marked(kind: Kind, marks: ColumnElement) -> Select:
        mark = func.jsonb_array_elements(marks).table_valued("value", name=kind.name.lower())
        value = mark.c.value.cast(JSONB)
        name = func.coalesce(value["group"].astext, value["name"].astext)
        return rows(kind, name).join(mark, true()).where(~side.left_out)

    each = union_all(
        marked(Kind.ERROR, its_rows.errors),
        marked(Kind.NOTE, its_rows.notes),
        rows(Kind.READY, literal(Kind.READY.value)).where(*conditions.nothing),
        rows(Kind.LEFT_OUT, literal(Kind.LEFT_OUT.value)).where(side.left_out),
    ).subquery()
    number = func.count(each.c.id.distinct())
    query = select(each.c.name, each.c.kind, number, number.filter(each.c.is_ready)).group_by(
        each.c.name, each.c.kind
    )
    found = [(name, Kind(kind), *counts) for name, kind, *counts in session.execute(query)]
    kinds = {
        Filter.ALL: tuple(Kind),
        Filter.ERRORS: (Kind.ERROR,),
        Filter.READY: (Kind.READY, Kind.NOTE),
    }
    order = list(Kind)
    return {
        only: sorted(
            (
                StatusCount(name, kind, ready if only is Filter.READY else count)
                for name, kind, count, ready in found
                if kind in wanted and (ready or only is not Filter.READY)
            ),
            key=lambda status: (order.index(status.kind), -status.count, status.name),
        )
        for only, wanted in kinds.items()
    }


def _matches(side: Side, search: str) -> Sequence[ColumnElement[bool]]:
    text = clean_text(search)
    if not text:
        return ()
    return (or_(*(column.icontains(text, autoescape=True) for column in side.searched)),)


def _show(
    row: Base,
    invoice: Base,
    serial: int,
    invoice_rows: int,
    left_out: bool,
    alone: bool,
    serials: dict[int, int],
) -> Shown:
    errors, notes = (
        [_with_serial(mark, serials) for mark in marks] for marks in (row.errors, row.notes)
    )
    marks = [*errors, *notes]
    first = marks[0]["name"] if marks else "Ready"
    status = "Left out" if left_out else first
    # An error offers it, but it's for the whole row, so it's shown beside Leave out invoice
    can_remove = any(Choice.REMOVE_ROW in mark.get("choices", ()) for mark in marks)
    errors, notes = ([_without_remove(mark) for mark in marks] for marks in (errors, notes))
    if row.added:
        choices = (Choice.REMOVE_ROW,)
    elif alone:
        choices = (Choice.BRING_BACK_ROW if left_out else Choice.LEAVE_OUT_ROW,)
    elif left_out:
        choices = (Choice.BRING_BACK,)
    elif can_remove:
        choices = (Choice.REMOVE_ROW, Choice.LEAVE_OUT)
    else:
        choices = (Choice.LEAVE_OUT,)
    more = max(len(marks) - 1, 0)
    return Shown(
        serial, invoice_rows, status, more, left_out, alone, invoice, row, errors, notes, choices
    )


def _without_remove(mark: dict) -> dict:
    choices = [choice for choice in mark.get("choices", ()) if choice != Choice.REMOVE_ROW]
    return mark | {"choices": choices} if "choices" in mark else mark


def _with_serial(mark: dict, serials: dict[int, int]) -> dict:
    if "other_row" not in mark:
        return mark
    serial = str(serials[mark["other_row"]])
    return mark | {key: mark[key].replace(ROW, serial) for key in ("why", "line")}
