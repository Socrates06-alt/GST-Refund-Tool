"""The JSON of Statement 1A, in the layout and order of the utility.

An entry is one invoice as it goes in the file, still without its serial number. Each side makes
its own entries. Everything here is the same for both.
"""

import json
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal

from app.core.dates import Month
from app.core.document_type import DocumentType
from app.core.money import ZERO, add_up
from app.export.reversals import NO_REVERSALS, Reversals

MAX_ROWS = 9991  # the utility's sheet has rows 20 to 10010
SERIAL = "sno"


@dataclass(frozen=True)
class Entry:
    values: dict
    rows: int


@dataclass(frozen=True)
class Layout:
    """How one side of the sheet is named in the JSON."""

    type: str
    rows: str
    columns: Mapping[str, str]  # the JSON's name and the column of 1A, in the utility's order
    may_be_blank: Collection[str]
    added_up: Sequence[str]  # amounts to compare with the sheet, by the JSON's name

    def write_row(self, row: object) -> dict:
        """Only for a row without errors, so nothing the utility needs is blank."""
        values = {}
        for name, column in self.columns.items():
            value = getattr(row, column)
            if value is None:
                if column not in self.may_be_blank:
                    raise ValueError(f"{column} is blank")
                value = ZERO
            values[name] = value if isinstance(value, Decimal) else str(value)
        return values


@dataclass(frozen=True)
class Heading:
    gstin: str
    first: Month
    last: Month
    reversals: Reversals

    def as_json(self) -> dict:
        return {
            "gstin": self.gstin,
            "fromFp": self.first.as_claim,
            "toFp": self.last.as_claim,
            "refundRsn": "INVITC",
            "version": "3.0",
            "rvslData": self.reversals.as_json(),
        }


@dataclass(frozen=True)
class Statement:
    """One finished file."""

    content: bytes
    invoices: int
    rows: int


def make_statements(heading: Heading, entries: Iterable[Entry]) -> list[Statement]:
    """One file, or several if there are too many rows. Each is numbered from 1.

    The reversals go only in the last one, and the others have 0, or they'd be counted again.
    """
    *earlier, last = split(entries)
    without = replace(heading, reversals=NO_REVERSALS)
    return [*(_make(without, group) for group in earlier), _make(heading, last)]


def split(entries: Iterable[Entry], most: int = MAX_ROWS) -> Iterator[list[Entry]]:
    """Fills one file after another, without cutting an invoice."""
    group, rows = [], 0
    for entry in entries:
        if group and rows + entry.rows > most:
            yield group
            group, rows = [], 0
        group.append(entry)
        rows += entry.rows
    if group:
        yield group


def _make(heading: Heading, entries: Sequence[Entry]) -> Statement:
    numbered = [
        {SERIAL: str(number)} | entry.values for number, entry in enumerate(entries, start=1)
    ]
    statement = heading.as_json() | {"stmt01A": numbered}
    content = write_json(statement).encode("ascii")
    if read_json(content) != statement:
        raise RuntimeError("the JSON doesn't read back as it was written")
    return Statement(content, len(entries), sum(entry.rows for entry in entries))


def write_json(value: object) -> str:
    """Python's own writer would turn exact amounts into approximate ones."""
    if isinstance(value, Decimal):
        return "0" if value.is_zero() else f"{value.normalize():f}"  # 18, not 18.00
    if isinstance(value, dict):
        return "{" + ",".join(f"{json.dumps(k)}:{write_json(v)}" for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ",".join(map(write_json, value)) + "]"
    if isinstance(value, str):
        return json.dumps(value)  # takes care of symbols such as \ in a name
    raise TypeError(value)


def read_json(content: bytes) -> dict:
    return json.loads(content, parse_int=Decimal, parse_float=Decimal)


def check_against_sheet(
    statements: Iterable[Statement], layout: Layout, sheet: Sequence[tuple[str, Sequence]]
) -> None:
    """Reads the finished files again: each amount must add up to the sheet's.

    The sheet is the type and the rows of each document of this side.
    """
    every = [one for each in statements for one in read_json(each.content)["stmt01A"]]
    written = [one for one in every if layout.rows in one]
    rows = sum(len(one[layout.rows]) for one in written)
    if len(written) != len(sheet) or rows != sum(len(rows) for _, rows in sheet):
        raise RuntimeError("the JSON has more or fewer rows than the sheet")
    for kind in DocumentType:
        ours = [r for one in written if one[layout.type] == kind for r in one[layout.rows]]
        kept = [row for document_type, rows in sheet if document_type == kind for row in rows]
        for name in layout.added_up:
            theirs = add_up(*(getattr(row, layout.columns[name]) for row in kept))
            if add_up(*(row[name] for row in ours)) != theirs:
                raise RuntimeError(f"{name} in the JSON doesn't add up to the sheet")
