"""The sheet as it's shown: rows with their Sr. No. and status, filters, search and counts."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy import ColumnElement, Select, and_, func, literal, or_, select, true, union_all
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

from app.core.text import clean_text
from app.inward.review.change import last_change
from app.inward.review.marks import ROW, Choice
from app.inward.review.recheck import recheck
from app.inward.review.to_correct import columns_to_correct
from app.setup.claims import get_draft
from app.storage.records import get_own
from app.storage.tables import Claim, Client, InwardInvoice, InwardRow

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
    invoice: InwardInvoice
    row: InwardRow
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
    to_correct: list[str]  # the columns needed to correct these rows. Only under Errors


_HAS_ERRORS = func.jsonb_array_length(InwardRow.errors) > 0
_HAS_NOTES = func.jsonb_array_length(InwardRow.notes) > 0
_NOTHING = (~InwardInvoice.left_out, ~_HAS_ERRORS, ~_HAS_NOTES)
_FILTERS: dict[Filter, tuple[ColumnElement[bool], ...]] = {
    Filter.ALL: (),
    Filter.ERRORS: (~InwardInvoice.left_out, _HAS_ERRORS),
    Filter.READY: (~InwardInvoice.left_out, ~_HAS_ERRORS),
}


def open_review(session: Session, client: Client, claim_id: int) -> None:
    """Checks everything again, as the master or another claim may have changed since."""
    recheck(session, client, get_draft(session, client, claim_id))


def list_rows(
    session: Session,
    client: Client,
    claim_id: int,
    *,
    only: Filter = Filter.ALL,
    statuses: Sequence[str] = (),
    search: str = "",
    start: int = 0,
    limit: int | None = PAGE,
    of: Collection[int] | None = None,
) -> Page:
    """One page of the sheet, or only the rows of some invoices, such as after a change."""
    claim = get_own(session, Claim, client.id, claim_id)
    # Rows are numbered over the whole claim, whatever is filtered
    order = (InwardInvoice.position, InwardRow.position)
    numbered = (
        select(
            InwardRow.id,
            func.row_number().over(order_by=order).label("serial"),
            func.count().over(partition_by=InwardRow.invoice_id).label("invoice_rows"),
        )
        .join(InwardInvoice, InwardInvoice.id == InwardRow.invoice_id)
        .where(InwardInvoice.claim_id == claim.id)
        .subquery()
    )
    wanted = (*_FILTERS[only], *_has_any(statuses), *_matches(search))
    query = (
        select(InwardRow, InwardInvoice, numbered.c.serial, numbered.c.invoice_rows)
        .join(InwardInvoice, InwardInvoice.id == InwardRow.invoice_id)
        .join(numbered, numbered.c.id == InwardRow.id)
        .where(*wanted)
    )
    if of is not None:
        query = query.where(InwardInvoice.id.in_(of))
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
    change = last_change(session, claim)
    return Page(
        rows,
        found,
        count_rows(session, claim),
        count_statuses(session, claim),
        change and change.id,
        columns_to_correct(session, claim, wanted) if only is Filter.ERRORS else [],
    )


def count_rows(session: Session, claim: Claim) -> dict[Filter, int]:
    query = (
        select(*(func.count().filter(*wanted) if wanted else func.count()
                 for wanted in _FILTERS.values()))
        .select_from(InwardRow)
        .join(InwardInvoice, InwardInvoice.id == InwardRow.invoice_id)
        .where(InwardInvoice.claim_id == claim.id)
    )  # fmt: skip
    return dict(zip(_FILTERS, session.execute(query).one(), strict=True))


def count_statuses(session: Session, claim: Claim) -> dict[Filter, list[StatusCount]]:
    """How many rows have each status, those with the most first. Only what the claim has."""

    def rows(kind: Kind, name: ColumnElement[str]) -> Select:
        is_ready = (~_HAS_ERRORS).label("is_ready")
        return (
            select(InwardRow.id, is_ready, literal(kind.value).label("kind"), name.label("name"))
            .join(InwardInvoice, InwardInvoice.id == InwardRow.invoice_id)
            .where(InwardInvoice.claim_id == claim.id)
        )

    def marked(kind: Kind, marks: ColumnElement) -> Select:
        mark = func.jsonb_array_elements(marks).table_valued("value", name=kind.name.lower())
        value = mark.c.value.cast(JSONB)
        name = func.coalesce(value["group"].astext, value["name"].astext)
        return rows(kind, name).join(mark, true()).where(~InwardInvoice.left_out)

    each = union_all(
        marked(Kind.ERROR, InwardRow.errors),
        marked(Kind.NOTE, InwardRow.notes),
        rows(Kind.READY, literal(Kind.READY.value)).where(*_NOTHING),
        rows(Kind.LEFT_OUT, literal(Kind.LEFT_OUT.value)).where(InwardInvoice.left_out),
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


def _has_any(statuses: Sequence[str]) -> Sequence[ColumnElement[bool]]:
    return (or_(*map(_has_status, statuses)),) if statuses else ()


def _has_status(status: str) -> ColumnElement[bool]:
    if status == Kind.READY:
        return and_(*_NOTHING)
    if status == Kind.LEFT_OUT:
        return InwardInvoice.left_out
    has = [
        marks.contains([{key: status}])
        for marks in (InwardRow.errors, InwardRow.notes)
        for key in ("name", "group")
    ]
    return and_(~InwardInvoice.left_out, or_(*has))


def _matches(search: str) -> Sequence[ColumnElement[bool]]:
    """Supplier, GSTIN, number or HSN."""
    text = clean_text(search)
    if not text:
        return ()
    columns = (InwardInvoice.name, InwardInvoice.gstin, InwardInvoice.number, InwardRow.hsn)
    return (or_(*(column.icontains(text, autoescape=True) for column in columns)),)


def _show(
    row: InwardRow, invoice: InwardInvoice, serial: int, invoice_rows: int, serials: dict[int, int]
) -> Shown:
    errors, notes = (
        [_with_serial(mark, serials) for mark in marks] for marks in (row.errors, row.notes)
    )
    marks = [*errors, *notes]
    first = marks[0]["name"] if marks else "Ready"
    status = "Left out" if invoice.left_out else first
    # An error offers it, but it's for the whole row, so it's shown beside Leave out invoice
    can_remove = any(Choice.REMOVE_ROW in mark.get("choices", ()) for mark in marks)
    errors, notes = ([_without_remove(mark) for mark in marks] for marks in (errors, notes))
    if row.added:
        choices = (Choice.REMOVE_ROW,)
    elif invoice.left_out:
        choices = (Choice.BRING_BACK,)
    elif can_remove:
        choices = (Choice.REMOVE_ROW, Choice.LEAVE_OUT)
    else:
        choices = (Choice.LEAVE_OUT,)
    more = max(len(marks) - 1, 0)
    return Shown(serial, invoice_rows, status, more, invoice, row, errors, notes, choices)


def _without_remove(mark: dict) -> dict:
    choices = [choice for choice in mark.get("choices", ()) if choice != Choice.REMOVE_ROW]
    return mark | {"choices": choices} if "choices" in mark else mark


def _with_serial(mark: dict, serials: dict[int, int]) -> dict:
    if "other_row" not in mark:
        return mark
    serial = str(serials[mark["other_row"]])
    return mark | {key: mark[key].replace(ROW, serial) for key in ("why", "line")}
