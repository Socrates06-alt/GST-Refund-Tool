"""Reads GSTR-1: the JSON from the portal, as it is or in the portal's ZIP.

The tables 1A has a place for are read document by document. The others are only counted.
"""

import json
import zipfile
from collections.abc import Callable, Iterable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from io import BytesIO

from app.core.dates import Month, read_date
from app.core.document_number import clean_number
from app.core.document_type import DocumentType
from app.core.gstin import clean_gstin
from app.core.money import ZERO, add_up, read_amount, read_number
from app.core.problems import Unreadable
from app.core.text import clean_text
from app.readers.errors import cannot_read_gstr_1, not_a_gstr_1, not_filed
from app.readers.table import UnreadCell

MOST_OPENED = 300 * 1024 * 1024  # bytes, once a ZIP is opened, so a harmful one can't fill the disk

B2B, CDNR, B2CL, CDNUR, B2CS = "b2b", "cdnr", "b2cl", "cdnur", "b2cs"
NAMES = {B2B: "B2B", CDNR: "B2B notes", B2CL: "B2C-Large", CDNUR: "B2C-Large notes",
         B2CS: "B2C-Small"}  # fmt: skip
REGULAR = "R"
_TYPES = {
    "DE": "Deemed exports",
    "SEWP": "SEZ",
    "SEWOP": "SEZ",
    "CBW": "Sales from a bonded warehouse",
}
REVERSE_CHARGE = "Reverse charge sales"
_OTHERS = {
    "exp": "Exports",
    "nil": "Nil-rated, exempt and non-GST",
    "at": "Advances",
    "txpd": "Advances adjusted",
    "b2ba": "Amended B2B invoices",
    "b2cla": "Amended B2C-Large invoices",
    "b2csa": "Amended B2C-Small",
    "cdnra": "Amended B2B notes",
    "cdnura": "Amended B2C-Large notes",
    "expa": "Amended exports",
    "ata": "Amended advances",
    "txpda": "Amended advances adjusted",
}
HSN_SUMMARY = "hsn"
_NOT_SALES = {HSN_SUMMARY, "hsna", "doc_issue"}  # summaries of what's in the other tables
_VALUES = ("txval", "ad_amt", "expt_amt", "nil_amt", "ngsup_amt")
_COLUMNS = {
    "value": ("txval", "Taxable Value"),
    "igst": ("iamt", "Integrated Tax"),
    "cgst": ("camt", "Central Tax"),
    "sgst": ("samt", "State/UT Tax"),
    "cess": ("csamt", "Cess"),
}


@dataclass(frozen=True)
class RateLine:
    """What a document, or B2C-Small, has at one tax rate."""

    rate: Decimal | None
    value: Decimal | None
    igst: Decimal | None
    cgst: Decimal | None
    sgst: Decimal | None
    cess: Decimal | None


@dataclass(frozen=True)
class Document:
    """One invoice or note exactly as GSTR-1 has it. Never changed later."""

    section: str
    row: int
    gstin: str  # the buyer's
    type: DocumentType | None
    number: str
    date: date | None
    lines: tuple[RateLine, ...]


@dataclass(frozen=True)
class SmallTotal(RateLine):
    row: int = 0
    place: str = ""


@dataclass(frozen=True)
class OtherTable:
    """A table that isn't used, or a kind of sale in a table that is."""

    name: str
    documents: int
    value: Decimal


@dataclass(frozen=True)
class Amendment:
    """Which earlier document it corrects."""

    section: str
    gstin: str
    number: str
    date: date | None


@dataclass
class Gstr1:
    month: Month
    gstin: str
    documents: list[Document] = field(default_factory=list)
    small: list[SmallTotal] = field(default_factory=list)
    others: list[OtherTable] = field(default_factory=list)
    amendments: list[Amendment] = field(default_factory=list)
    unread: list[UnreadCell] = field(default_factory=list)
    by_hsn: dict[str, Decimal] = field(default_factory=dict)  # its HSN summary's taxable values


def is_gstr_1_file(content: bytes) -> bool:
    """A JSON or a ZIP, by what's inside. An Excel file is a ZIP too."""
    if content.startswith(b"PK"):
        try:
            return "[Content_Types].xml" not in zipfile.ZipFile(BytesIO(content)).namelist()
        except zipfile.BadZipFile:
            return False
    return content.lstrip(b"\xef\xbb\xbf \t\r\n")[:1] in (b"{", b"[")


def read_gstr_1(content: bytes) -> Gstr1:
    """If the portal gave a month in several files in one ZIP, they're read as one."""
    parts = [part for part in _open(content) if _is_gstr_1(part)]
    if not parts:
        raise not_a_gstr_1()
    result = None
    for part in parts:
        if not clean_text(part.get("fil_dt")):
            raise not_filed()
        month, gstin = Month.read(part["fp"]), clean_gstin(part["gstin"])
        if result is None:
            result = Gstr1(month, gstin)
        elif (result.month, result.gstin) != (month, gstin):
            raise not_a_gstr_1()  # a ZIP of several months or clients
        _Reader(result).read(part)
    return result


def _open(content: bytes) -> list[object]:
    try:
        if content.startswith(b"PK"):
            return [_parse(one) for one in _unzip(content)]
        return [_parse(content)]
    except Exception as error:  # a damaged file can fail in almost any way
        raise cannot_read_gstr_1() from error


def _unzip(content: bytes) -> Iterator[bytes]:
    left = MOST_OPENED
    with zipfile.ZipFile(BytesIO(content)) as archive:
        for name in sorted(archive.namelist()):
            if not name.lower().endswith(".json"):
                continue
            with archive.open(name) as file:
                opened = file.read(left + 1)
            left -= len(opened)
            if left < 0:
                raise ValueError("the ZIP is too big once opened")
            yield opened


def _parse(content: bytes) -> object:
    """Amounts stay exact."""
    return json.loads(content.decode("utf-8-sig"), parse_float=Decimal, parse_int=Decimal)


def _is_gstr_1(made: object) -> bool:
    """A 2B has neither at the top, and a 3B has its month under another name."""
    if not isinstance(made, dict) or not clean_gstin(made.get("gstin")):
        return False
    try:
        return bool(Month.read(made.get("fp")))
    except Unreadable:
        return False


def _list(value: object) -> list[dict]:
    """A table that isn't a list of groups has nothing that can be read."""
    return [one for one in value if isinstance(one, dict)] if isinstance(value, list) else []


class _Reader:
    """Reads one JSON into the result. Remembers every value it couldn't read."""

    def __init__(self, result: Gstr1) -> None:
        self.result = result
        self._counts: dict[str, list[Decimal]] = {}

    def read(self, made: Mapping[str, object]) -> None:
        for group in _list(made.get(B2B)):
            self._documents(B2B, group, _list(group.get("inv")))
        for group in _list(made.get(B2CL)):
            self._documents(B2CL, {}, _list(group.get("inv")))
        for group in _list(made.get(CDNR)):
            self._documents(CDNR, group, _list(group.get("nt")))
        self._documents(CDNUR, {}, _list(made.get(CDNUR)))
        for line in _list(made.get(B2CS)):
            row = len(self.result.small) + 1
            self.result.small.append(
                SmallTotal(*self._line(B2CS, row, line), row=row, place=clean_text(line.get("pos")))
            )
        for line in _hsn_lines(made.get(HSN_SUMMARY)):
            hsn = clean_text(line["hsn_sc"])
            value = _amount(line.get("txval")) or ZERO
            self.result.by_hsn[hsn] = self.result.by_hsn.get(hsn, ZERO) + value
        for name, table in made.items():
            if name not in (*NAMES, *_NOT_SALES) and isinstance(table, dict | list):
                self._count(name, table)
        self.result.others += [
            OtherTable(name, len(values), add_up(*values)) for name, values in self._counts.items()
        ]

    def _documents(self, table: str, group: Mapping, documents: Iterable[dict]) -> None:
        is_note = table in (CDNR, CDNUR)
        for made in documents:
            if not_used := _why_not_used(table, made):
                self._counts.setdefault(not_used, []).append(_add_up(made))
                continue
            row = len(self.result.documents) + 1
            number, on = ("nt_num", "nt_dt") if is_note else ("inum", "idt")
            kind = DocumentType.INVOICE
            if is_note:
                kind = self._read(table, row, "Type of Document", made.get("ntty"), _note_type)
            lines = [
                self._line(table, row, _details(item), is_note=is_note)
                for item in _list(made.get("itms"))
            ]
            self.result.documents.append(
                Document(
                    section=table,
                    row=row,
                    gstin=clean_gstin(group.get("ctin")),
                    type=kind,
                    number=clean_number(made.get(number)),
                    date=self._read(table, row, "Date", made.get(on), read_date),
                    lines=tuple(RateLine(*line) for line in lines),
                )
            )

    def _line(self, table: str, row: int, made: Mapping, *, is_note: bool = False) -> Sequence:
        rate = self._read(table, row, "Tax Rate", made.get("rt"), read_number)
        amounts = [
            self._read(table, row, column, made.get(name), read_amount)
            for name, column in _COLUMNS.values()
        ]
        if is_note:  # a credit note is subtracted later, by its type
            amounts = [amount if amount is None else abs(amount) for amount in amounts]
        return (rate, *amounts)

    def _read[T](
        self, table: str, row: int, column: str, value: object, reader: Callable[[object], T]
    ) -> T | None:
        """The value. One that can't be read counts as blank, and is listed."""
        try:
            return reader(value)
        except Unreadable:
            unread = UnreadCell(NAMES[table], row, column, clean_text(value))
            self.result.unread.append(unread)
            return None

    def _count(self, name: str, table: object) -> None:
        documents = [
            (group, one)
            for group in _list(table.get("inv") if isinstance(table, dict) else table)
            for one in _list(group.get("inv")) + _list(group.get("nt")) or [group]
        ]
        for group, one in documents:
            value = _add_up(one)
            if name == "nil" and not value:
                continue  # it always has a line for each kind of sale, even with nothing in it
            self._counts.setdefault(_OTHERS.get(name, f"Table {name}"), []).append(value)
            if number := clean_number(one.get("oinum") or one.get("ont_num")):
                on = _date_or_none(one.get("oidt") or one.get("ont_dt"))
                gstin = clean_gstin(group.get("ctin"))
                self.result.amendments.append(Amendment(name, gstin, number, on))


def _hsn_lines(table: object) -> Iterator[dict]:
    """Those with tax, as 1A has no place for the rest. Newer files have B2B and B2C apart."""
    if not isinstance(table, dict):
        return
    for lines in table.values():
        for line in _list(lines):
            rate, *taxes = (_amount(line.get(name)) for name in ("rt", "iamt", "camt", "samt"))
            if clean_text(line.get("hsn_sc")) and (rate or (rate is None and any(taxes))):
                yield line


def _why_not_used(table: str, made: Mapping) -> str:
    """1A has no place for these, even in a table it uses. Blank if it's used."""
    if table == CDNUR:
        kind = clean_text(made.get("typ")).upper()
        return "" if kind == "B2CL" else "Notes on exports"
    if table == B2CL:
        return ""
    kind = clean_text(made.get("inv_typ")).upper()
    if kind and kind != REGULAR:
        return _TYPES.get(kind, f"Invoice type {kind}")
    return REVERSE_CHARGE if clean_text(made.get("rchrg")).upper() == "Y" else ""


def _details(item: dict) -> Mapping:
    """An item's amounts are inside another level, except in exports."""
    inside = item.get("itm_det")
    return inside if isinstance(inside, dict) else item


def _note_type(value: object) -> DocumentType | None:
    text = clean_text(value).upper()
    if not text:
        return None
    known = {"C": DocumentType.CREDIT_NOTE, "D": DocumentType.DEBIT_NOTE}
    if text not in known:
        raise Unreadable(value)
    return known[text]


def _date_or_none(value: object) -> date | None:
    try:
        return read_date(value)
    except Unreadable:
        return None


def _add_up(made: object) -> Decimal:
    """Every taxable value inside, however deep, for a layout that isn't known."""
    if isinstance(made, list):
        return add_up(*map(_add_up, made))
    if not isinstance(made, dict):
        return ZERO
    own = [_amount(made.get(name)) for name in _VALUES]
    return add_up(*own, *(_add_up(v) for v in made.values() if isinstance(v, dict | list)))


def _amount(value: object) -> Decimal | None:
    try:
        return read_amount(value)
    except Unreadable:
        return None
