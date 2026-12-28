"""Reads a master file. Its rows are checked in app/setup/master.py, as typed rows are too."""

from dataclasses import dataclass

from app.core.category import read_category
from app.core.gstin import clean_gstin
from app.core.hsn import clean_hsn
from app.core.text import clean_text
from app.readers.excel import open_sheets
from app.readers.table import Heading, UnreadCell, find_table

HEADINGS = {
    "gstin": Heading("Supplier GSTIN"),
    "name": Heading("Supplier Name"),
    "hsn": Heading("HSN"),
    "category": Heading("Category"),
}


@dataclass(frozen=True)
class MasterRow:
    gstin: str
    name: str
    hsn: str
    category: str


@dataclass(frozen=True)
class MasterFile:
    rows: tuple[MasterRow, ...]
    unread: tuple[UnreadCell, ...]


def read_master(content: bytes) -> MasterFile:
    table = find_table(open_sheets(content), HEADINGS)
    rows = tuple(
        MasterRow(
            gstin=row.text("gstin", clean_gstin),
            name=row.text("name"),
            hsn=row.text("hsn", clean_hsn),
            # An unknown category is kept as typed, so the client sees what to correct
            category=row.text("category", lambda value: read_category(value) or clean_text(value)),
        )
        for row in table
    )
    return MasterFile(rows, tuple(table.unread))
