"""Reads GSTR-2B: the B2B and B2B-CDNR sheets, and what the other sheets hold."""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.core.dates import Month, read_date
from app.core.document_number import clean_number
from app.core.document_type import DocumentType
from app.core.gstin import check_gstin, clean_gstin
from app.core.money import add_up, read_amount
from app.core.problems import Unreadable
from app.core.text import clean_text
from app.readers.errors import FileError, gstin_unknown, month_unknown, sheet_missing
from app.readers.excel import Row, Sheets, open_sheets
from app.readers.table import Heading, TableRow, UnreadCell, find_table

B2B = "B2B"
CDNR = "B2B-CDNR"
READ_ME = "Read me"


@dataclass(frozen=True)
class Document:
    """One invoice or note exactly as 2B has it. Never changed later."""

    sheet: str
    row: int
    gstin: str
    name: str
    type: DocumentType | None
    number: str
    date: date | None
    invoice_type: str
    reverse_charge: bool | None
    value: Decimal | None
    igst: Decimal | None
    cgst: Decimal | None
    sgst: Decimal | None
    cess: Decimal | None
    itc_available: bool | None
    # Only for notes: whether the client said ITC is to be reduced, and by how much
    itc_to_be_reduced: bool | None = None
    declared_reduction: Decimal | None = None


@dataclass(frozen=True)
class Amendment:
    """Which earlier document a row of B2BA or B2B-CDNRA changes."""

    sheet: str
    row: int
    gstin: str
    number: str
    date: date | None


@dataclass(frozen=True)
class Gstr2b:
    month: Month
    gstin: str
    documents: tuple[Document, ...]
    other_sheets: Mapping[str, int]  # rows in each sheet that isn't used
    amendments: tuple[Amendment, ...]
    unread: tuple[UnreadCell, ...]


COMMON = {
    "gstin": Heading("GSTIN of supplier"),
    "name": Heading("Trade/Legal name"),
    "reverse_charge": Heading("Supply Attract Reverse Charge"),
    "value": Heading("Taxable Value"),
    "igst": Heading("Integrated Tax", under="Tax Amount"),
    "cgst": Heading("Central Tax", under="Tax Amount"),
    "sgst": Heading("State/UT Tax", under="Tax Amount"),
    "cess": Heading("Cess", under="Tax Amount"),
    "itc_available": Heading("ITC Availability"),
}
INVOICE_HEADINGS = COMMON | {
    "number": Heading("Invoice number"),
    "invoice_type": Heading("Invoice type"),
    "date": Heading("Invoice Date"),
}
DECLARED = "Amount declared by taxpayer for ITC reduction"
# Files from before the client could declare a reduction don't have these columns
REDUCTION = {
    "less_igst": Heading("Integrated Tax", under=DECLARED, optional=True),
    "less_cgst": Heading("Central Tax", under=DECLARED, optional=True),
    "less_sgst": Heading("State/UT Tax", under=DECLARED, optional=True),
    "less_cess": Heading("Cess", under=DECLARED, optional=True),
}
NOTE_HEADINGS = COMMON | REDUCTION | {
    "to_be_reduced": Heading("Whether ITC to be reduced (Taxpayer's Input)", optional=True),
    "number": Heading("Note number"),
    "type": Heading("Note type"),
    "invoice_type": Heading("Note Supply type"),
    "date": Heading("Note date"),
}  # fmt: skip
ORIGINAL = "Original Details"
AMENDED = {
    "B2BA": {
        "gstin": Heading("GSTIN of supplier"),
        "number": Heading("Invoice number", under=ORIGINAL),
        "date": Heading("Invoice Date", under=ORIGINAL),
    },
    "B2B-CDNRA": {
        "gstin": Heading("GSTIN of supplier"),
        "number": Heading("Note number", under=ORIGINAL),
        "date": Heading("Note date", under=ORIGINAL),
    },
}

_MONTH_IN_NAME = re.compile(r"(?<![0-9])(?:0[1-9]|1[0-2])20[0-9]{2}(?![0-9])")
_GSTIN_IN_NAME = re.compile(r"(?<![0-9A-Z])[0-9A-Z]{15}(?![0-9A-Z])")


def read_gstr_2b(content: bytes, file_name: str) -> Gstr2b:
    sheets = open_sheets(content)
    for name in (B2B, CDNR):
        if name not in sheets:
            raise sheet_missing(name)

    month, gstin = _month_and_gstin(sheets.get(READ_ME, []), file_name)
    invoices = find_table({B2B: sheets[B2B]}, INVOICE_HEADINGS, heading_rows=2)
    notes = find_table({CDNR: sheets[CDNR]}, NOTE_HEADINGS, heading_rows=2)
    documents = [_read_document(row, DocumentType.INVOICE) for row in invoices]
    documents += [_read_document(row, row.read("type", _read_note_type)) for row in notes]

    others = {
        name: count
        for name, rows in sheets.items()
        if name not in (B2B, CDNR, READ_ME) and (count := sum(map(_is_document, rows)))
    }
    return Gstr2b(
        month=month,
        gstin=gstin,
        documents=tuple(documents),
        other_sheets=others,
        amendments=_read_amendments(sheets),
        unread=(*invoices.unread, *notes.unread),
    )


def _read_document(row: TableRow, kind: DocumentType | None) -> Document:
    reduced = [row.read(field, _read_declared) for field in REDUCTION]
    return Document(
        sheet=row.table.sheet,
        row=row.number,
        gstin=row.text("gstin", clean_gstin),
        name=row.text("name"),
        type=kind,
        number=row.text("number", clean_number),
        date=row.read("date", read_date),
        invoice_type=row.text("invoice_type"),
        reverse_charge=row.read("reverse_charge", _read_yes_no),
        value=row.read("value", read_amount),
        igst=row.read("igst", read_amount),
        cgst=row.read("cgst", read_amount),
        sgst=row.read("sgst", read_amount),
        cess=row.read("cess", read_amount),
        itc_available=row.read("itc_available", _read_yes_no),
        itc_to_be_reduced=row.read("to_be_reduced", _read_reduced),
        declared_reduction=add_up(*reduced) if any(r is not None for r in reduced) else None,
    )


def _read_yes_no(value: object) -> bool | None:
    text = clean_text(value).lower()
    if not text:
        return None
    if text not in ("yes", "y", "no", "n"):
        raise Unreadable(value)
    return text.startswith("y")


def _read_note_type(value: object) -> DocumentType | None:
    text = clean_text(value).lower()
    if not text:
        return None
    for kind in (DocumentType.CREDIT_NOTE, DocumentType.DEBIT_NOTE):
        if text == kind.lower():
            return kind
    raise Unreadable(value)


def _is_na(value: object) -> bool:
    """The portal writes NA when the client declared nothing."""
    return clean_text(value).upper() == "NA"


def _read_reduced(value: object) -> bool | None:
    return None if _is_na(value) else _read_yes_no(value)


def _read_declared(value: object) -> Decimal | None:
    return None if _is_na(value) else read_amount(value)


def _month_and_gstin(read_me: list[Row], file_name: str) -> tuple[Month, str]:
    """From "Read me". Whatever it doesn't have comes from the file name."""
    details = _read_me_details(read_me)
    try:
        month = Month.from_2b(details.get("tax period"), details.get("financial year"))
    except Unreadable:
        found = _MONTH_IN_NAME.search(file_name)
        if not found:
            raise month_unknown() from None
        month = Month.read(found[0])

    gstin = clean_gstin(details.get("gstin"))
    if check_gstin(gstin):
        names = _GSTIN_IN_NAME.findall(file_name.upper())
        gstin = next((name for name in names if not check_gstin(name)), "")
    if not gstin:
        raise gstin_unknown()
    return month, gstin


def _read_me_details(rows: list[Row]) -> dict[str, object]:
    """Each label with the next filled cell on its row. Only the first of each label counts."""
    details: dict[str, object] = {}
    for row in rows:
        filled = [value for value in row if clean_text(value)]
        if len(filled) >= 2:
            details.setdefault(clean_text(filled[0]).lower(), filled[1])
    return details


def _is_document(row: Row) -> bool:
    """Whether a row of any sheet holds a document. Each has a date, and headings never do."""
    return any(_is_date(value) for value in row)


def _is_date(value: object) -> bool:
    try:
        return read_date(value) is not None
    except Unreadable:
        return False


def _read_amendments(sheets: Sheets) -> tuple[Amendment, ...]:
    amendments = []
    for name, headings in AMENDED.items():
        if name not in sheets:
            continue
        try:
            table = find_table({name: sheets[name]}, headings, heading_rows=3)
        except FileError:
            continue  # these sheets aren't used, so they never stop a 2B. The rows are counted
        amendments += [
            Amendment(
                sheet=name,
                row=row.number,
                gstin=row.text("gstin", clean_gstin),
                number=row.text("number", clean_number),
                date=row.read("date", read_date),
            )
            for row in table
        ]
    return tuple(amendments)
