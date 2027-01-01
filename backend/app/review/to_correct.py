"""Which columns of the sheet are needed to correct the errors of some rows."""

from collections.abc import Sequence

from sqlalchemy import ColumnElement, func, or_, select, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

from app.review.cells import TAXES
from app.review.side import Side
from app.storage.tables import Claim


def columns_to_correct(
    session: Session, side: Side, claim: Claim, shown: Sequence[ColumnElement[bool]]
) -> list[str]:
    """In the order of 1A. A tax is left out if the rows with wrong amounts don't have it."""
    invoices, its_rows = side.tables.invoices, side.tables.rows
    rows = (
        select(its_rows.errors, *(getattr(its_rows, tax) for tax in TAXES))
        .join(invoices, invoices.id == its_rows.invoice_id)
        .where(invoices.claim_id == claim.id, *shown)
        .subquery()
    )
    error = func.jsonb_array_elements(rows.c.errors).table_valued("value", name="error")
    value = error.c.value.cast(JSONB)
    query = select(value["field"].astext, value["name"].astext).select_from(rows)
    errors = session.execute(query.join(error, true()).distinct()).all()
    needs_taxes = [
        {key: value}
        for key, others in (("field", side.with_field), ("name", side.with_name))
        for value, columns in others.items()
        if set(TAXES) <= set(columns)
    ]
    counts = session.execute(
        select(*(func.count(rows.c[tax]) for tax in TAXES)).where(
            or_(*(rows.c.errors.contains([mark]) for mark in needs_taxes))
        )
    ).one()
    blank = {tax for tax, count in zip(TAXES, counts, strict=True) if not count}

    wrong = {field for field, _ in errors}
    others = {
        column
        for field, name in errors
        for column in (*side.with_field.get(field, ()), *side.with_name.get(name, ()))
    }
    return [column for column in side.columns if column in wrong | (others - blank)]
