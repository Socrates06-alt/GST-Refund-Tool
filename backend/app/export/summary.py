"""What the summaries of both sides are made of."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, fields
from datetime import date
from decimal import Decimal

from app.core.document_type import DocumentType
from app.core.file_kind import FileKind
from app.core.money import ZERO, add_up, write_rate
from app.readers.register import Entry
from app.storage.tables import ClaimFile


@dataclass(frozen=True)
class Totals:
    """Invoices and debit notes added, and credit notes subtracted."""

    value: Decimal = ZERO
    igst: Decimal = ZERO
    cgst: Decimal = ZERO
    sgst: Decimal = ZERO
    cess: Decimal = ZERO
    total_tax: Decimal = ZERO

    def plus(self, other: "Totals", times: int = 1) -> "Totals":
        names = (field.name for field in fields(self))
        return Totals(*(getattr(self, name) + times * getattr(other, name) for name in names))


@dataclass(frozen=True)
class About:
    """Which invoice a line of the summary is about."""

    name: str
    gstin: str
    type: str
    number: str
    date: date | None


@dataclass(frozen=True)
class LeftOut:
    about: About
    value: Decimal
    tax: Decimal


@dataclass(frozen=True)
class ChangedRate:
    about: About
    old: str  # such as "12%, 18%"
    new: str


@dataclass(frozen=True)
class CloseMatch:
    about: About
    register_number: str


@dataclass(frozen=True)
class Repeat:
    about: About
    times: int  # it's in the register


@dataclass(frozen=True)
class ChangedValue:
    about: About
    column: str
    old: str  # in the portal's file
    new: str  # in 1A


@dataclass(frozen=True)
class OnlyInRegister:
    party: str
    gstin: str
    number: str
    date: date | None
    value: Decimal
    tax: Decimal


@dataclass(frozen=True)
class CountedAsBlank:
    file: str
    sheet: str
    row: int
    column: str
    text: str


@dataclass(frozen=True)
class Part:
    """Some of the documents in 1A, added up without a minus sign."""

    documents: int
    totals: Totals


# --- Making them --------------------------------------------------------------------------


def total_of(each: Iterable[Totals]) -> Totals:
    result = Totals()
    for one in each:
        result = result.plus(one)
    return result


def sign(document_type: str) -> int:
    """Credit notes are subtracted."""
    return -1 if document_type == DocumentType.CREDIT_NOTE else 1


def totals_of(rows: Iterable[object]) -> Totals:
    """The rows of one document, without a minus sign."""
    rows = list(rows)
    value, *taxes = (
        add_up(*(getattr(row, name) for row in rows))
        for name in ("value", "igst", "cgst", "sgst", "cess")
    )
    return Totals(value, *taxes, add_up(*taxes))


def parts(documents: Iterable[tuple[str, Sequence]]) -> tuple[Part, Part]:
    """Those added, and those subtracted. Each document is its type and its rows."""
    groups: dict[int, list[Sequence]] = {1: [], -1: []}
    for document_type, rows in documents:
        groups[sign(document_type)].append(rows)
    added, subtracted = (
        Part(len(each), total_of(map(totals_of, each))) for each in groups.values()
    )
    return added, subtracted


def write_rates(rates: Iterable[Decimal | None]) -> str:
    """Such as "12%, 18%"."""
    return ", ".join("No rate" if rate is None else f"{write_rate(rate)}%" for rate in rates)


def register_entry(entry: Entry) -> OnlyInRegister:
    tax = entry.igst + entry.cgst + entry.sgst
    first = entry.items[0]
    return OnlyInRegister(first.party, entry.gstin, entry.number, entry.date, entry.value, tax)


def blank_cells(files: Iterable[ClaimFile], *kinds: FileKind) -> list[CountedAsBlank]:
    """Cells that couldn't be read, in the files of one side."""
    return [CountedAsBlank(f.name, **cell) for f in files if f.kind in kinds for cell in f.unread]
