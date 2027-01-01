"""The outward columns of 1A, and reading what the client types in them."""

from collections.abc import Callable
from dataclasses import fields

from app.core.dates import read_date
from app.core.document_number import clean_number
from app.core.document_type import DocumentType
from app.core.hsn import clean_hsn
from app.core.money import read_amount
from app.outward.from_gstr1 import Details, SupplyType
from app.review.cells import TAXES, pick_from, read_rate, read_with

# In the order of 1A, with the names the client sees
COLUMNS = {
    "supply_type": "Type of Outward Supply",
    "document_type": "Type of Document",
    "number": "No.",
    "date": "Date",
    "hsn": "HSN/SAC",
    "value": "Taxable Value",
    "rate": "Tax Rate",
    "igst": "Integrated Tax",
    "cgst": "Central Tax",
    "sgst": "State/UT Tax",
    "cess": "Cess",
}

DETAILS = tuple(field.name for field in fields(Details))  # the same on every row of a document
AMOUNTS = ("value", *TAXES)

OPTIONS: dict[str, tuple[str, ...]] = {
    # B2C-Small has no documents of its own, so none can be changed to it
    "supply_type": (SupplyType.B2B, SupplyType.B2C_LARGE),
    "document_type": tuple(DocumentType),
}

_READ: dict[str, Callable] = {
    **{name: pick_from(*options) for name, options in OPTIONS.items()},
    "number": clean_number,
    "date": read_date,
    "hsn": clean_hsn,
    "rate": read_rate,
    **dict.fromkeys(AMOUNTS, read_amount),
}


def read_cell(field: str, typed: object) -> tuple[object, str]:
    return read_with(_READ, field, typed)
