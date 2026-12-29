"""Which columns of the sheet are needed to correct the errors of some rows."""

from collections.abc import Sequence

from sqlalchemy import ColumnElement, func, or_, select, true
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Session

from app.inward.review.columns import COLUMNS, TAXES
from app.storage.tables import Claim, InwardInvoice, InwardRow

_AMOUNTS = ("rate", "value", *TAXES)

# An error is on one column, but some can't be corrected without seeing others.
_WITH_FIELD = {
    "category": ("hsn",),
    "blocked": ("hsn",),
    "value": _AMOUNTS,
    "igst": _AMOUNTS,
    "cgst": _AMOUNTS,
    "sgst": _AMOUNTS,
    "total_tax": TAXES,
    "eligible": ("blocked",),
    "eligible_itc": ("blocked", "eligible", "total_tax"),
}
_WITH_NAME = {
    "Duplicate row": _AMOUNTS,  # they're added to the other row
    "Not in 2B": ("gstin",),
    "Same invoice twice": ("gstin",),
}
_NEEDS_TAXES = [
    {key: value}
    for key, others in (("field", _WITH_FIELD), ("name", _WITH_NAME))
    for value, columns in others.items()
    if set(TAXES) <= set(columns)
]


def columns_to_correct(
    session: Session, claim: Claim, shown: Sequence[ColumnElement[bool]]
) -> list[str]:
    """In the order of 1A. A tax is left out if the rows with wrong amounts don't have it."""
    rows = (
        select(InwardRow.errors, *(getattr(InwardRow, tax) for tax in TAXES))
        .join(InwardInvoice, InwardInvoice.id == InwardRow.invoice_id)
        .where(InwardInvoice.claim_id == claim.id, *shown)
        .subquery()
    )
    error = func.jsonb_array_elements(rows.c.errors).table_valued("value", name="error")
    value = error.c.value.cast(JSONB)
    query = select(value["field"].astext, value["name"].astext).select_from(rows)
    errors = session.execute(query.join(error, true()).distinct()).all()
    counts = session.execute(
        select(*(func.count(rows.c[tax]) for tax in TAXES)).where(
            or_(*(rows.c.errors.contains([mark]) for mark in _NEEDS_TAXES))
        )
    ).one()
    blank = {tax for tax, count in zip(TAXES, counts, strict=True) if not count}

    wrong = {field for field, _ in errors}
    others = {
        column
        for field, name in errors
        for column in (*_WITH_FIELD.get(field, ()), *_WITH_NAME.get(name, ()))
    }
    return [column for column in COLUMNS if column in wrong | (others - blank)]
