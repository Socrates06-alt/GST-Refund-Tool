"""Reads a master file. Its rows are checked in app/setup/master.py, as typed rows are too."""

from dataclasses import dataclass

from app.core.category import read_category
from app.core.gstin import clean_gstin
from app.core.hsn import clean_hsn
from app.core.text import clean_text
from app.readers.errors import master_empty
from app.readers.excel import open_sheets
from app.readers.table import Heading, UnreadCell, find_places, find_table, is_empty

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
    """From the first sheet that has rows, as a blank form can come before the filled one."""
    sheets = open_sheets(content)
    filled = {}
    for name, rows in sheets.items():
        found = find_places({name: rows}, HEADINGS)
        if len(found.places) == len(HEADINGS) and not all(map(is_empty, rows[found.start + 1 :])):
            filled[name] = rows
    table = find_table(filled or sheets, HEADINGS)
    rows = tuple(MasterRow.clean(**{field: row.text(field) for field in HEADINGS}) for row in table)
    if not rows:
        raise master_empty()
    return MasterFile(rows, tuple(table.unread))
