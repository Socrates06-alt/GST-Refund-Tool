"""Reads a file of items and their HSNs. Its rows are checked in app/setup/items.py."""

from dataclasses import dataclass

from app.core.hsn import clean_hsn
from app.readers.errors import no_rows
from app.readers.excel import open_sheets
from app.readers.table import Heading, UnreadCell, find_filled_table

HEADINGS = {"item": Heading("Item"), "hsn": Heading("HSN/SAC", or_text="HSN")}


@dataclass(frozen=True)
class ItemsFile:
    rows: tuple[tuple[str, str], ...]  # the item and its HSN
    unread: tuple[UnreadCell, ...]


def read_items(content: bytes) -> ItemsFile:
    table = find_filled_table(open_sheets(content), HEADINGS)
    rows = tuple((row.text("item"), clean_hsn(row.text("hsn"))) for row in table)
    if not rows:
        raise no_rows("items")
    return ItemsFile(rows, tuple(table.unread))
