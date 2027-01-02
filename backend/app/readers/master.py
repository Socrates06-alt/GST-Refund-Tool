"""Reads a master file. Its rows are checked in app/setup/master.py, as typed rows are too."""

from dataclasses import dataclass

from app.core.category import read_category
from app.core.gstin import clean_gstin
from app.core.hsn import clean_hsn
from app.core.text import clean_text
from app.readers.errors import no_rows
from app.readers.excel import open_sheets
from app.readers.table import Heading, UnreadCell, find_filled_table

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

    @classmethod
    def clean(cls, gstin: object, name: object, hsn: object, category: object) -> "MasterRow":
        """A row in standard form, whether it's typed or from a file."""
        return cls(
            gstin=clean_gstin(gstin),
            name=clean_text(name),
            hsn=clean_hsn(hsn),
            # An unknown category is kept as typed, so the client sees what to correct
            category=read_category(category) or clean_text(category),
        )


@dataclass(frozen=True)
class MasterFile:
    rows: tuple[MasterRow, ...]
    unread: tuple[UnreadCell, ...]


def read_master(content: bytes) -> MasterFile:
    table = find_filled_table(open_sheets(content), HEADINGS)
    rows = tuple(MasterRow.clean(**{field: row.text(field) for field in HEADINGS}) for row in table)
    if not rows:
        raise no_rows("suppliers")
    return MasterFile(rows, tuple(table.unread))
