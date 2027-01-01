"""Reads a purchase or sales register, and groups its items into invoices."""

import hashlib
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import astuple, dataclass
from datetime import date
from decimal import Decimal

from app.core.dates import financial_year, read_date
from app.core.document_number import clean_number
from app.core.gstin import clean_gstin
from app.core.hsn import clean_hsn
from app.core.money import add_up, read_amount, read_number
from app.core.text import clean_text
from app.readers.excel import Sheets
from app.readers.table import Heading, TableRow, UnreadCell, find_table

# Kerala flood cess (KFC) isn't here on purpose: it isn't GST, and isn't in 2B
HEADINGS = {
    "number": Heading("Inv/Ref No"),
    "date": Heading("Inv/Ref Date"),
    "party": Heading("Party Name"),
    "gstin": Heading("GSTIN"),
    "item": Heading("Stock Item Name"),
    "group": Heading("Stock Group"),
    "hsn": Heading("HSN Code"),
    "value": Heading("Amount"),
    "igst": Heading("IGST Amt"),
    "cgst": Heading("CGST Amt"),
    "sgst": Heading("SGST Amt"),
    "igst_rate": Heading("IGST %", optional=True),
    "cgst_rate": Heading("CGST %", optional=True),
    "sgst_rate": Heading("SGST %", optional=True),
}
# The same columns, but the client's own number is the voucher's, and Inv/Ref No is blank
SALES_HEADINGS = HEADINGS | {"number": Heading("Voucher No"), "date": Heading("Voucher Date")}


@dataclass(frozen=True)
class Item:
    row: int
    number: str
    date: date | None
    party: str
    gstin: str
    item: str
    group: str
    hsn: str
    value: Decimal | None
    igst: Decimal | None
    cgst: Decimal | None
    sgst: Decimal | None
    igst_rate: Decimal | None
    cgst_rate: Decimal | None
    sgst_rate: Decimal | None


@dataclass(frozen=True)
class Register:
    items: tuple[Item, ...]
    grand_total: Decimal | None
    fingerprint: str
    unread: tuple[UnreadCell, ...]


@dataclass(frozen=True)
class Entry:
    """All the items of one invoice in the register."""

    items: tuple[Item, ...]

    @property
    def gstin(self) -> str:
        return self.items[0].gstin

    @property
    def number(self) -> str:
        return self.items[0].number

    @property
    def date(self) -> date | None:
        """The invoice's date, or None if its items don't have the same one."""
        dates = {item.date for item in self.items}
        return dates.pop() if len(dates) == 1 else None

    @property
    def year(self) -> str:
        return _year(self.items[0])

    @property
    def value(self) -> Decimal:
        return add_up(*(item.value for item in self.items))

    @property
    def igst(self) -> Decimal:
        return add_up(*(item.igst for item in self.items))

    @property
    def cgst(self) -> Decimal:
        return add_up(*(item.cgst for item in self.items))

    @property
    def sgst(self) -> Decimal:
        return add_up(*(item.sgst for item in self.items))


def read_register(sheets: Sheets, headings: Mapping[str, Heading] = HEADINGS) -> Register:
    table = find_table(sheets, headings)
    items, grand_total = [], None
    for row in table:
        if _is_grand_total(row):
            grand_total = row.read("value", read_amount)
        else:
            items.append(_read_item(row))
    return Register(tuple(items), grand_total, _fingerprint(items), tuple(table.unread))


def _is_grand_total(row: TableRow) -> bool:
    return not row.text("number") and any(
        clean_text(value).lower() == "grand total" for value in row.values
    )


def _read_item(row: TableRow) -> Item:
    return Item(
        row=row.number,
        number=row.text("number", clean_number),
        date=row.read("date", read_date),
        party=row.text("party"),
        gstin=row.text("gstin", clean_gstin),
        item=row.text("item"),
        group=row.text("group"),
        hsn=row.text("hsn", clean_hsn),
        value=row.read("value", read_amount),
        igst=row.read("igst", read_amount),
        cgst=row.read("cgst", read_amount),
        sgst=row.read("sgst", read_amount),
        igst_rate=row.read("igst_rate", read_number),
        cgst_rate=row.read("cgst_rate", read_number),
        sgst_rate=row.read("sgst_rate", read_number),
    )


def _fingerprint(items: Iterable[Item]) -> str:
    """The same for the same items, whatever the file's name or the order of its rows."""
    lines = sorted(repr([str(value) for value in astuple(item)[1:]]) for item in items)
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def _year(item: Item) -> str:
    return financial_year(item.date) if item.date else ""


def group_items(items: Iterable[Item]) -> tuple[list[Entry], list[Entry]]:
    """Groups the items of all registers by GSTIN, invoice number and financial year.

    Gives the entries that can be matched, and those that can't because they have no GSTIN.
    """
    groups: dict[tuple, list[Item]] = defaultdict(list)
    for item in items:
        # Without a number, one date is the most that can be one invoice. Without a GSTIN, one party
        key = (
            item.gstin or ("no GSTIN", item.party),
            item.number or ("no number", item.date),
            _year(item),
        )
        groups[key].append(item)
    entries = [Entry(tuple(group)) for group in groups.values()]
    return [e for e in entries if e.gstin], [e for e in entries if not e.gstin]


def group_sales(items: Iterable[Item]) -> list[Entry]:
    """Groups the lines by number and financial year, as the client gives each number once.

    A line without a number or a date can't be matched, so it's left out.
    """
    groups: dict[tuple, list[Item]] = defaultdict(list)
    for item in items:
        if item.number and item.date:
            groups[item.number, _year(item)].append(item)
    return [Entry(tuple(group)) for group in groups.values()]
