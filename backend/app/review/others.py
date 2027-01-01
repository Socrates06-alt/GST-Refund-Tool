"""Documents that clash with another: the same number in this claim, or in another of the client."""

from collections import defaultdict
from collections.abc import Callable, Collection, Hashable, Sequence
from dataclasses import dataclass
from datetime import date

from sqlalchemy import ColumnElement, and_, func, select
from sqlalchemy.orm import Session, aliased

from app.core.dates import financial_year
from app.core.document_type import DocumentType
from app.review.found import claim_names
from app.review.marks import ROW, Mark
from app.review.side import Tables
from app.storage.tables import Base, Claim, Client

# What two invoices must have alike besides the number, and which ones can clash at all
type Conditions = Callable[[type[Base], type[Base]], Sequence[ColumnElement[bool]]]


@dataclass(frozen=True)
class Other:
    """Another document with the same number, not left out."""

    document_type: str
    date: date | None
    first_row: int
    claim: str = ""  # its months, if it's in another claim of this client


def same_number(
    session: Session, tables: Tables, claim: Claim, ids: Collection[int], also: Conditions
) -> set[int]:
    """The claim's other invoices with the same number as one of these."""
    mine, other = aliased(tables.invoices), aliased(tables.invoices)
    query = select(other.id).where(
        *_same(mine, other, also), mine.id.in_(ids), other.claim_id == claim.id
    )
    return set(session.scalars(query))


def _same(mine: type[Base], other: type[Base], also: Conditions) -> tuple[ColumnElement[bool], ...]:
    return (
        other.id != mine.id,
        func.upper(other.number) == func.upper(mine.number),
        mine.number != "",
        *also(mine, other),
    )


def find_others(
    session: Session,
    tables: Tables,
    client: Client,
    claim: Claim,
    ids: Collection[int] | None,
    also: Conditions,
) -> dict[int, list[Other]]:
    """For each invoice, those with the same number in any claim of this client."""
    mine, other = aliased(tables.invoices), aliased(tables.invoices)
    first_row = (
        select(tables.rows.id)
        .where(tables.rows.invoice_id == other.id)
        .order_by(tables.rows.position)
        .limit(1)
        .scalar_subquery()
    )
    query = (
        select(mine.id, other.document_type, other.date, first_row, other.claim_id)
        .select_from(mine)
        .join(other, and_(*_same(mine, other, also)))
        .join(Claim, Claim.id == other.claim_id)
        .where(mine.claim_id == claim.id, Claim.client_id == client.id, ~other.left_out)
        .order_by(mine.id, other.claim_id != claim.id, other.claim_id, other.position)
    )
    if ids is not None:
        query = query.where(mine.id.in_(ids))
    found = session.execute(query).all()
    names = claim_names(session, {row.claim_id for row in found} - {claim.id})
    others = defaultdict(list)
    for invoice_id, document_type, on, row_id, claim_id in found:
        others[invoice_id].append(Other(document_type, on, row_id, names.get(claim_id, "")))
    return others


def check_clashes(
    invoice: object, others: Sequence[Other], *, twice: str, whose: str = ""
) -> list[Mark]:
    """`twice` says it of the same invoice, and `whose` is added for a note of one supplier."""
    found: dict[str, Mark] = {}
    for other in others:
        if not (invoice.date and other.date):
            continue
        if financial_year(invoice.date) != financial_year(other.date):
            continue
        place = f"the {other.claim} claim" if other.claim else f"row {ROW}"
        other_row = None if other.claim else other.first_row
        if invoice.document_type == other.document_type:
            line = f"Leave {'this one' if other.claim else 'one of them'} out"
            why = twice.format(place=place)
            mark = Mark("Same invoice twice", line, "number", why, other_row=other_row)
        elif {invoice.document_type, other.document_type} == {
            DocumentType.CREDIT_NOTE,
            DocumentType.DEBIT_NOTE,
        }:
            ours, theirs = invoice.document_type.lower(), other.document_type.lower()
            why = f"This {ours} has the same number as the {theirs} in {place}{whose}."
            line = "Correct the number that's wrong, or leave one of them out"
            if other.claim:
                line = "Correct this number, or leave this one out"
            mark = Mark("Same note number", line, "number", why, other_row=other_row)
        else:
            continue
        found.setdefault(mark.name, mark)
    return list(found.values())


def check_alike(
    rows: Sequence, row: object, key_of: Callable[[object], Hashable | None], what: str
) -> list[Mark]:
    """Rows that are alike are joined at once, so this is only for safety."""
    key = key_of(row)
    for other in rows:
        if key and other is not row and key_of(other) == key:
            why = f"This row and row {ROW} have the same {what}, so they must be one."
            line = "Add this row's amounts to that one, then remove this row"
            return [Mark("Duplicate row", line, "hsn", why, other_row=other.id)]
    return []
