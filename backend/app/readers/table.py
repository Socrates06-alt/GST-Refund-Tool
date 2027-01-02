"""Finds a table by its headings, and reads its cells.

Columns are found by name, never by position, as the real files don't all have the same columns.
"""

import re
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass

from app.core.problems import Unreadable
from app.core.text import clean_text
from app.readers.errors import columns_missing
from app.readers.excel import CELL_ERRORS, Row, Sheets

SEARCH_ROWS = 20

_IN_BRACKETS = re.compile(r"\([^)]*\)")
_NOT_PART_OF_NAME = re.compile(r"[^a-z0-9%]")


@dataclass(frozen=True)
class Heading:
    text: str
    under: str = ""  # the bigger heading above it, needed only if the name comes twice
    optional: bool = False
    or_text: str = ""  # another name it can have


@dataclass(frozen=True)
class UnreadCell:
    """A cell counted as blank because it couldn't be read. Listed in the export summary."""

    sheet: str
    row: int
    column: str
    text: str


@dataclass(frozen=True)
class Column:
    """The headings above one column, from the biggest to its own."""

    path: tuple[str, ...]

    def is_for(self, heading: Heading) -> bool:
        names = [_key(text) for text in (heading.text, heading.or_text) if text]
        return self.path[-1] in names and (
            not heading.under or _key(heading.under) in self.path[:-1]
        )


def _key(text: object) -> str:
    """Ignores capitals, spaces, symbols and units, so "Taxable Value (₹)" is "taxablevalue"."""
    return _NOT_PART_OF_NAME.sub("", _IN_BRACKETS.sub("", clean_text(text)).lower())


def is_empty(row: Row) -> bool:
    return not any(clean_text(value) for value in row)


def _columns(rows: Sequence[Row]) -> dict[int, Column]:
    """The columns under one or more heading rows.

    A joined heading has its text only in the first of its cells, so it's carried to the right
    for the smaller headings under it.
    """
    carried = [""] * len(rows)
    columns = {}
    for place in range(max(map(len, rows), default=0)):
        own = [_key(row[place]) if place < len(row) else "" for row in rows]
        filled = [level for level, text in enumerate(own) if text]
        if not filled:
            continue
        for level in range(filled[0], len(rows)):
            carried[level] = own[level]
        columns[place] = Column(tuple(text for text in carried[: filled[-1] + 1] if text))
    return columns


class Table:
    """One sheet's rows below its headings. Remembers every cell it couldn't read."""

    def __init__(
        self, sheet: str, rows: Sequence[Row], first: int, places: Mapping[str, int],
        headings: Mapping[str, Heading],
    ) -> None:  # fmt: skip
        self.sheet = sheet
        self.unread: list[UnreadCell] = []
        self._rows = rows
        self._first = first
        self._places = places
        self._headings = headings

    def __iter__(self) -> Iterator["TableRow"]:
        for place in range(self._first, len(self._rows)):
            if not is_empty(self._rows[place]):
                yield TableRow(self, place + 1, self._rows[place])

    def value(self, row: Row, field: str) -> object:
        place = self._places.get(field)
        return row[place] if place is not None and place < len(row) else None

    def note_unread(self, row: int, field: str, value: object) -> None:
        heading = self._headings[field]
        name = f"{heading.under}, {heading.text}" if heading.under else heading.text
        self.unread.append(UnreadCell(self.sheet, row, name, clean_text(value)))


@dataclass(frozen=True)
class TableRow:
    table: Table
    number: int  # as Excel shows it
    values: Row

    def read[T](
        self, field: str, reader: Callable[[object], T], blank: T | None = None
    ) -> T | None:
        """The cell's value. One that can't be read counts as blank, and is listed."""
        value = self.table.value(self.values, field)
        try:
            if isinstance(value, str) and value.strip() in CELL_ERRORS:
                raise Unreadable(value)
            return reader(value)
        except Unreadable:
            self.table.note_unread(self.number, field, value)
            return blank

    def text(self, field: str, reader: Callable[[object], str] = clean_text) -> str:
        return self.read(field, reader, blank="") or ""


@dataclass(frozen=True)
class Places:
    """Where the headings are: the sheet, the row they start in, and the column of each."""

    sheet: str
    start: int
    places: Mapping[str, int]


def find_places(sheets: Sheets, headings: Mapping[str, Heading], heading_rows: int = 1) -> Places:
    """In whichever sheet has most of them."""
    best = Places("", 0, {})
    for sheet, rows in sheets.items():
        for start in range(min(len(rows), SEARCH_ROWS)):
            columns = _columns(rows[start : start + heading_rows])
            places = {
                field: place
                for field, heading in headings.items()
                if (place := next((p for p, c in columns.items() if c.is_for(heading)), None))
                is not None
            }
            # If the rows begin above the headings, the last heading row would be taken as data.
            # So when the next row down finds just as many, the lower one is right.
            lower = sheet == best.sheet and best.start < start < best.start + heading_rows
            if len(places) > len(best.places) or (lower and len(places) == len(best.places)):
                best = Places(sheet, start, places)
    return best


def find_table(sheets: Sheets, headings: Mapping[str, Heading], *, heading_rows: int = 1) -> Table:
    """The table that has these headings."""
    found = find_places(sheets, headings, heading_rows)
    missing = [
        h.text for field, h in headings.items() if field not in found.places and not h.optional
    ]
    if missing:
        raise columns_missing(missing)
    first = found.start + heading_rows
    return Table(found.sheet, sheets[found.sheet], first, found.places, headings)


def find_filled_table(sheets: Sheets, headings: Mapping[str, Heading]) -> Table:
    """From the first sheet that has rows, as a blank form can come before the filled one."""
    filled = {}
    for name, rows in sheets.items():
        found = find_places({name: rows}, headings)
        if len(found.places) == len(headings) and not all(map(is_empty, rows[found.start + 1 :])):
            filled[name] = rows
    return find_table(filled or sheets, headings)
