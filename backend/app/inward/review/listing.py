"""The sheet as it's shown: rows with their Sr. No. and status, filters, search and counts."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from enum import StrEnum

from sqlalchemy import ColumnElement, func, or_, select
from sqlalchemy.orm import Session

from app.core.text import clean_text
from app.inward.review.change import last_change
from app.inward.review.marks import ROW, Choice
from app.inward.review.recheck import recheck
from app.setup.claims import get_draft
from app.storage.records import get_own
from app.storage.tables import Claim, Client, InwardInvoice, InwardRow

PAGE = 200


class Filter(StrEnum):
    ALL = "All"
    ERRORS = "Errors"
    READY = "Ready"


@dataclass(frozen=True)
class Shown:
    """One row of the sheet."""

    serial: int
    status: str
    more: int  # how many errors and notes come after the one in Status
    invoice: InwardInvoice
    row: InwardRow
    errors: list[dict]
    notes: list[dict]
    choices: tuple[Choice, ...]  # offered on every such row, below the errors and notes


@dataclass(frozen=True)
class Page:
    rows: list[Shown]
    found: int  # with this filter and search, on all pages
    counts: dict[Filter, int]
    last_change: int | None  # to undo


_HAS_ERRORS = func.jsonb_array_length(InwardRow.errors) > 0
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
        select(InwardRow.id, func.row_number().over(order_by=order).label("serial"))
        .join(InwardInvoice, InwardInvoice.id == InwardRow.invoice_id)
        .where(InwardInvoice.claim_id == claim.id)
        .subquery()
    )
    query = (
        select(InwardRow, InwardInvoice, numbered.c.serial)
        .join(InwardInvoice, InwardInvoice.id == InwardRow.invoice_id)
        .join(numbered, numbered.c.id == InwardRow.id)
        .where(*_FILTERS[only], *_matches(search))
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
    rows = [_show(row, invoice, serial, serials) for row, invoice, serial in page]
    change = last_change(session, claim)
    return Page(rows, found, count_rows(session, claim), change and change.id)


def count_rows(session: Session, claim: Claim) -> dict[Filter, int]:
    query = (
        select(*(func.count().filter(*wanted) if wanted else func.count()
                 for wanted in _FILTERS.values()))
        .select_from(InwardRow)
        .join(InwardInvoice, InwardInvoice.id == InwardRow.invoice_id)
        .where(InwardInvoice.claim_id == claim.id)
    )  # fmt: skip
    return dict(zip(_FILTERS, session.execute(query).one(), strict=True))


def _matches(search: str) -> Sequence[ColumnElement[bool]]:
    """Supplier, GSTIN, number or HSN."""
    text = clean_text(search)
    if not text:
        return ()
    columns = (InwardInvoice.name, InwardInvoice.gstin, InwardInvoice.number, InwardRow.hsn)
    return (or_(*(column.icontains(text, autoescape=True) for column in columns)),)


def _show(row: InwardRow, invoice: InwardInvoice, serial: int, serials: dict[int, int]) -> Shown:
    errors, notes = (
        [_with_serial(mark, serials) for mark in marks] for marks in (row.errors, row.notes)
    )
    marks = [*errors, *notes]
    first = marks[0]["name"] if marks else "Ready"
    status = "Left out" if invoice.left_out else first
    if row.added:
        choices = (Choice.REMOVE_ROW,)
    else:
        choices = (Choice.BRING_BACK if invoice.left_out else Choice.LEAVE_OUT,)
    return Shown(serial, status, max(len(marks) - 1, 0), invoice, row, errors, notes, choices)


def _with_serial(mark: dict, serials: dict[int, int]) -> dict:
    if "other_row" not in mark:
        return mark
    return mark | {"line": mark["line"].replace(ROW, str(serials[mark["other_row"]]))}
