"""The columns of 1A, and reading what the client types in them."""

from collections.abc import Callable
from dataclasses import fields

from app.core.category import Category
from app.core.dates import Month, read_date
from app.core.document_number import clean_number
from app.core.document_type import DocumentType
from app.core.gstin import clean_gstin
from app.core.hsn import clean_hsn
from app.core.money import read_amount
from app.core.problems import Unreadable
from app.core.text import clean_name, clean_text
from app.inward.from_2b import SUPPLY_TYPES, Details
from app.lists.blocked_credit import BlockedAnswer
from app.review.cells import TAXES, pick_from, read_rate, write

# In the order of 1A, with the names the client sees
COLUMNS = {
    "supply_type": "Type of Inward Supply",
    "gstin": "GSTIN of Supplier",
    "name": "Name of Supplier",
    "document_type": "Type of Document",
    "number": "No./B/E No.",
    "port_code": "Port Code",
    "date": "Date",
    "hsn": "HSN/SAC",
    "rate": "Tax Rate",
    "category": "Category",
    "value": "Taxable Value",
    "igst": "Integrated Tax",
    "cgst": "Central Tax",
    "sgst": "State/UT Tax",
    "cess": "Cess",
    "total_tax": "Total Tax Paid",
    "blocked": "ITC Not Available u/s 17(5)",
    "eligible": "Eligible for ITC",
    "eligible_itc": "Amount of Eligible ITC",
    "return_period": "GSTR-2B Return Period",
}

DETAILS = tuple(field.name for field in fields(Details))  # the same on every row of an invoice
AMOUNTS = ("value", *TAXES, "total_tax", "eligible_itc")


def _read_period(value: object) -> str:
    """Kept as typed if it isn't a month, and shown as an error."""
    try:
        return Month.read(value).as_period
    except Unreadable:
        return clean_text(value)


OPTIONS: dict[str, tuple[str, ...]] = {
    "supply_type": tuple(SUPPLY_TYPES.values()),
    "document_type": tuple(DocumentType),
    "category": tuple(Category),
    "blocked": tuple(BlockedAnswer),
    "eligible": tuple(BlockedAnswer),
}

_READ: dict[str, Callable] = {
    **{name: pick_from(*options) for name, options in OPTIONS.items()},
    "gstin": clean_gstin,
    "name": clean_name,
    "number": clean_number,
    "port_code": clean_text,
    "date": read_date,
    "return_period": _read_period,
    "hsn": clean_hsn,
    "rate": read_rate,
    **dict.fromkeys(AMOUNTS, read_amount),
}


def read_cell(field: str, typed: object) -> tuple[object, str]:
    """The value, and what was typed if it isn't a number or a date. Then the value is None."""
    try:
        value = _READ[field](typed)
    except Unreadable:
        return None, clean_text(typed)
    # A tax that doesn't apply is blank in 1A, not 0
    return (None if field in TAXES and not value else value), ""


def write_cell(field: str, value: object) -> str:
    """As the client reads it. Blank gives ""."""
    return write(value, is_rate=field == "rate")
