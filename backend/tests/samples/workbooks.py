"""Makes made-up files in the same layout as the real ones.

Nothing here comes from a client. To look at the files in Excel, run this from the backend folder:

    python -m tests.samples.workbooks samples
"""

import sys
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from io import BytesIO
from pathlib import Path

from openpyxl import Workbook
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet

from app.core.gstin import check_digit


def make_gstin(state: str, letter: str, number: int) -> str:
    """A GSTIN with a valid check digit, for a business that doesn't exist."""
    first_14 = f"{state}AAAA{letter}{number:04d}{letter}1Z"
    return first_14 + check_digit(first_14)


CLIENT = make_gstin("32", "S", 9)
OTHER_CLIENT = make_gstin("29", "M", 10)
NORTHGATE = ("Northgate Soles", make_gstin("32", "A", 1))
BLUEFERN = ("Bluefern Packaging", make_gstin("32", "B", 2))
KESTREL = ("Kestrel Adhesives", make_gstin("29", "C", 3))
HARBOUR = ("Harbour Freight Lines", make_gstin("32", "D", 4))


# --- GSTR-2B ------------------------------------------------------------------------------

TITLE = "Goods and Services Tax  - GSTR-2B"
TAXES = ("Integrated Tax(₹)", "Central Tax(₹)", "State/UT Tax(₹)", "Cess(₹)")

# A heading with a list of smaller headings under it, or None if it has none
Headings = Sequence[tuple[str, Sequence[str] | None]]

SUPPLIER: Headings = (("GSTIN of supplier", None), ("Trade/Legal name", None))
PLACE: Headings = (
    ("Place of supply", None),
    ("Supply Attract Reverse Charge", None),
    ("Taxable Value (₹)", None),
    ("Tax Amount", TAXES),
)
REDUCTION: Headings = (
    ("Whether ITC to be reduced (Taxpayer's Input)", None),
    ("Amount declared by taxpayer for ITC reduction", TAXES),
    ("Remarks", None),
)
FILING: Headings = (
    ("GSTR-1/IFF/GSTR-5 Period", None),
    ("GSTR-1/IFF/GSTR-5 Filing Date", None),
    ("ITC Availability", None),
    ("Reason", None),
    ("Applicable % of Tax Rate", None),
)
SOURCE: Headings = (("Source", None), ("IRN", None), ("IRN Date", None))
INVOICE = ("Invoice number", "Invoice type", "Invoice Date", "Invoice Value(₹)")
NOTE = ("Note number", "Note type", "Note Supply type", "Note date", "Note Value (₹)")

B2B: Headings = (*SUPPLIER, ("Invoice Details", INVOICE), *PLACE, *FILING, *SOURCE)
CDNR: Headings = (
    *SUPPLIER, ("Credit note/Debit note details", NOTE), *PLACE, *REDUCTION, *FILING, *SOURCE,
)  # fmt: skip


@dataclass(frozen=True)
class Invoice:
    supplier: tuple[str, str]
    number: str
    date: str
    value: float
    igst: float = 0
    cgst: float = 0
    sgst: float = 0
    cess: float = 0
    reverse_charge: str = "No"
    itc: str = "Yes"
    invoice_type: str = "Regular"

    @property
    def total(self) -> float:
        return round(self.value + self.igst + self.cgst + self.sgst + self.cess, 2)

    @property
    def amounts(self) -> list:
        return ["Kerala", self.reverse_charge, self.value, *self.taxes]

    @property
    def taxes(self) -> list[float]:
        return [self.igst, self.cgst, self.sgst, self.cess]

    @property
    def ending(self) -> list:
        # The supplier's own period, on purpose not the month of the 2B
        return ["Jan'25", "11/02/2025", self.itc, "", "100%", "E-Invoice", "", ""]

    def as_row(self) -> list:
        name, gstin = self.supplier
        details = [self.number, self.invoice_type, self.date, self.total]
        return [gstin, name, *details, *self.amounts, *self.ending]


@dataclass(frozen=True)
class Note(Invoice):
    note_type: str = "Credit Note"
    reduced: str = "NA"
    reduction: tuple = ("NA", "NA", "NA", "NA")

    def as_row(self) -> list:
        name, gstin = self.supplier
        details = [self.number, self.note_type, self.invoice_type, self.date, self.total]
        declared = [self.reduced, *self.reduction, "No remarks available"]
        return [gstin, name, *details, *self.amounts, *declared, *self.ending]


def put_headings(sheet: Worksheet, about: str, headings: Headings) -> None:
    """Rows 1 to 6, joined the way the portal joins them."""
    column = 1
    for heading, smaller in headings:
        sheet.cell(5, column, heading)
        if smaller:
            for place, text in enumerate(smaller):
                sheet.cell(6, column + place, text)
            last = column + len(smaller) - 1
            sheet.merge_cells(start_row=5, end_row=5, start_column=column, end_column=last)
            column = last + 1
        else:
            sheet.merge_cells(start_row=5, end_row=6, start_column=column, end_column=column)
            column += 1
    end = get_column_letter(column - 1)
    sheet["A1"], sheet["A4"] = TITLE, about
    sheet.merge_cells(f"A1:{end}3")
    sheet.merge_cells(f"A4:{end}4")


def gstr_2b(
    invoices: Iterable[Invoice] = (),
    notes: Iterable[Note] = (),
    *,
    gstin: str = CLIENT,
    period: tuple[str, str] | None = ("March", "2024-25"),
) -> Workbook:
    """A 2B. With no period, it has no "Read me" sheet, as some real files don't."""
    book = Workbook()
    book.remove(book.active)
    if period:
        read_me = book.create_sheet("Read me")
        read_me["A1"] = TITLE
        read_me.merge_cells("A1:F3")
        details = {
            "Financial Year": period[1],
            "Tax Period": period[0],
            "GSTIN": gstin,
            "Legal Name": "Sample Footwear Exports",
        }
        for row, (label, text) in enumerate(details.items(), start=4):
            read_me.cell(row, 1, label)
            read_me.cell(row, 3, text)
            read_me.merge_cells(start_row=row, end_row=row, start_column=1, end_column=2)
            read_me.merge_cells(start_row=row, end_row=row, start_column=3, end_column=6)

    sheets = {
        "B2B": ("Taxable inward supplies received from registered persons", B2B, invoices),
        "B2B-CDNR": ("Debit/Credit notes (Original)", CDNR, notes),
        # Names close to the ones the tool needs, which it must not use by mistake
        "B2B (ITC Reversal)": ("ITC Reversed - Others", B2B, ()),
        "B2B(Rejected)": ("ITC Rejected for taxable inward supplies", B2B, ()),
    }
    for name, (about, headings, documents) in sheets.items():
        sheet = book.create_sheet(name)
        put_headings(sheet, about, headings)
        for document in documents:
            sheet.append(document.as_row())
    return book


def add_amendments(book: Workbook, rows: Iterable[tuple[str, str, tuple[str, str]]]) -> None:
    """The B2BA sheet, which has one more heading row. Rows are (number, date, supplier)."""
    sheet = book.create_sheet("B2BA")
    sheet["A1"], sheet["A4"] = TITLE, "Amendments to previously filed invoices by supplier"
    sheet["A5"], sheet["C5"] = "Original Details", "Revised Details"
    sheet.merge_cells("A5:B5")
    sheet.merge_cells("C5:H5")
    top = ["Invoice number", "Invoice Date", "GSTIN of supplier", "Trade/Legal name"]
    for column, text in enumerate([*top, "Invoice Details"], start=1):
        sheet.cell(6, column, text)
    for column, text in enumerate(INVOICE, start=5):
        sheet.cell(7, column, text)
    sheet.merge_cells("E6:H6")
    for number, date, (name, gstin) in rows:
        sheet.append([number, date, gstin, name, f"{number}-R", "Regular", date, 100])


def to_bytes(book: Workbook) -> bytes:
    file = BytesIO()
    book.save(file)
    return file.getvalue()


# --- Purchase register --------------------------------------------------------------------


@dataclass(frozen=True)
class Item:
    supplier: tuple[str, str]
    number: str
    date: str
    name: str
    hsn: str
    amount: float
    rate: float
    igst: bool = False
    group: str = "RAW MATERIALS"

    def tax(self, share: float) -> float:
        return round(self.amount * share / 100, 2)

    def as_cells(self) -> dict[str, object]:
        half = 0 if self.igst else self.rate / 2
        full = self.rate if self.igst else 0
        cells = {
            "Voucher No": "101", "Voucher Date": self.date,
            "Inv/Ref No": self.number, "Inv/Ref Date": self.date,
            "Party Name": self.supplier[0], "GSTIN": self.supplier[1],
            "City": "", "State": "Kerala", "State Code": "32",
            "Stock Item Name": self.name, "Stock Group": self.group, "HSN Code": self.hsn,
            "Qty": 1, "Unit": "NOS-NUMBERS", "Amount": self.amount,
            "SGST %": half, "SGST Amt": self.tax(half),
            "CGST %": half, "CGST Amt": self.tax(half),
            "IGST %": full, "IGST Amt": self.tax(full),
            "KFC %": 0, "KFC Amt": 0,
        }  # fmt: skip
        cells["Total"] = round(self.amount + 2 * self.tax(half) + self.tax(full), 2)
        return cells


ADDED_UP = ("Amount", "SGST Amt", "CGST Amt", "IGST Amt", "KFC Amt", "Total")


def register(items: Iterable[Item], *, short: bool = False) -> Workbook:
    """A register. The short layout has no City or KFC columns, like one of the real ones."""
    rows = [item.as_cells() for item in items]
    left_out = {"City", "KFC %", "KFC Amt"} if short else set()
    headings = [h for h in Item(NORTHGATE, "", "", "", "", 0, 0).as_cells() if h not in left_out]

    book = Workbook()
    sheet = book.active
    sheet.title = "GSTPurchaseRegister"
    sheet["A1"], sheet["B1"] = "Purchase Register", "1-Mar-25 to 31-Mar-25"
    sheet.merge_cells("B1:F1")
    sheet.append(headings)
    for row in rows:
        sheet.append([row[heading] for heading in headings])
    total = {heading: round(sum(row[heading] for row in rows), 2) for heading in ADDED_UP}
    total["Party Name"] = "Grand Total"
    sheet.append([total.get(heading) for heading in headings])
    return book


# --- Master -------------------------------------------------------------------------------


def master(rows: Iterable[tuple[tuple[str, str], object, str]]) -> Workbook:
    """Rows are (supplier, HSN, category)."""
    book = Workbook()
    sheet = book.active
    sheet.title = "Master"
    sheet.append(["Supplier GSTIN", "Supplier Name", "HSN", "Category"])
    for (name, gstin), hsn, category in rows:
        sheet.append([gstin, name, hsn, category])
    return book


def items(rows: Iterable[tuple[str, object]], hsn: str = "HSN/SAC") -> Workbook:
    """Rows are (item, HSN). The file also has what the screen shows after them."""
    book = Workbook()
    book.active.append(["Item", hsn, "First found in"])
    for row in rows:
        book.active.append([*row, "March 2025"])
    return book


# --- One small month ----------------------------------------------------------------------


@dataclass
class SampleMonth:
    invoices: list[Invoice] = field(default_factory=list)
    notes: list[Note] = field(default_factory=list)
    items: list[Item] = field(default_factory=list)
    master_rows: list = field(default_factory=list)


def march() -> SampleMonth:
    soles = Invoice(NORTHGATE, "NS/2207", "04/03/2025", 48200, cgst=4338, sgst=4338)
    return SampleMonth(
        invoices=[
            soles,
            replace(soles, number="NS/2215", value=10000, cgst=750, sgst=750),
            Invoice(KESTREL, "KA/5481", "12/03/2025", 25000, igst=4500),
            Invoice(HARBOUR, "HF-118", "20/02/2025", 8000, cgst=200, sgst=200,
                    reverse_charge="Yes"),
        ],
        notes=[Note(BLUEFERN, "BP/CN/4", "25/03/2025", 1500, cgst=90, sgst=90)],
        items=[
            Item(NORTHGATE, "NS/2207", "4-Mar-25", "PU SOLE", "640620", 48200, 18),
            Item(NORTHGATE, "NS/2215", "4-Mar-25", "TPR SOLE", "640620", 5000, 12),
            Item(NORTHGATE, "NS/2215", "4-Mar-25", "SOLE MOULD", "84804900", 5000, 18,
                 group="Fixed Asset"),
            Item(KESTREL, "KA 5481", "12-Mar-25", "ADHESIVE", "BOX", 25000, 18, igst=True),
        ],
        master_rows=[
            (NORTHGATE, 640620, "Inputs"),
            (NORTHGATE, 84804900, "Capital Goods"),
            (KESTREL, 350691, "Inputs"),
        ],
    )  # fmt: skip


def save_samples(folder: Path) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    month = march()
    gstr_2b(month.invoices, month.notes).save(folder / f"032025_{CLIENT}_GSTR2B.xlsx")
    register(month.items).save(folder / "Purchase register March 2025.xlsx")
    master(month.master_rows).save(folder / "Master.xlsx")


if __name__ == "__main__":
    save_samples(Path(sys.argv[1] if len(sys.argv) > 1 else "samples"))
