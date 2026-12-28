"""Short ways to make 2B invoices, register entries and a master for the tests."""

from datetime import date
from decimal import Decimal as D

from app.core.dates import Month
from app.core.document_type import DocumentType
from app.inward.fill import Choices, fill_all, identities
from app.inward.from_2b import TwoBInvoice
from app.inward.rows import Master
from app.readers.gstr_2b import Document
from app.readers.master import MasterRow
from app.readers.register import Item, group_items
from tests.samples.workbooks import KESTREL, NORTHGATE

SUPPLIER, OTHER = NORTHGATE[1], KESTREL[1]
MARCH = Month(2025, 3)
DAY = date(2025, 3, 4)
CREDIT, DEBIT = DocumentType.CREDIT_NOTE, DocumentType.DEBIT_NOTE


def amount(value):
    return None if value is None else D(str(value))


def invoice(number="A/1", value=50000, tax=9000, *, igst=0, cess=0, month=MARCH, **more):
    """The tax is split into CGST and SGST."""
    fields = {
        "sheet": "B2B", "row": 7, "gstin": SUPPLIER, "name": NORTHGATE[0],
        "type": DocumentType.INVOICE, "number": number, "date": DAY, "invoice_type": "Regular",
        "reverse_charge": False, "value": amount(value), "igst": amount(igst),
        "cgst": amount(tax) / 2, "sgst": amount(tax) / 2, "cess": amount(cess),
        "itc_available": True,
    }  # fmt: skip
    return TwoBInvoice.of(Document(**(fields | more)), month)


def item(number="A/1", value=50000, rate=18, *, igst=False, tax=None, **more):
    """The tax follows the rate, unless it's given."""
    rate, value = amount(rate), amount(value)
    tax = value * (rate or 0) / 100 if tax is None else amount(tax)
    half = rate and rate / 2
    fields = {
        "row": 3, "number": number, "date": DAY, "party": NORTHGATE[0], "gstin": SUPPLIER,
        "item": "PU SOLE", "group": "RAW MATERIALS", "hsn": "640620", "value": value,
        "igst": tax if igst else D(0), "cgst": D(0) if igst else tax / 2,
        "sgst": D(0) if igst else tax / 2,
        "igst_rate": rate if igst else D(0), "cgst_rate": D(0) if igst else half,
        "sgst_rate": D(0) if igst else half,
    }  # fmt: skip
    return Item(**(fields | more))


def master(*rows):
    """Rows are (HSN, category), or (HSN, category, GSTIN)."""
    return Master(
        MasterRow(gstin[0] if gstin else SUPPLIER, "", hsn, category)
        for hsn, category, *gstin in rows
    )


SOLES = master(("640620", "Inputs"))


def entries(*items):
    return group_items(items)[0]


def fill(two_b, *items, using=SOLES, answers=None, **choices):
    """Fills one invoice."""
    chosen = {identities([two_b])[0]: Choices(**choices)}
    [filled] = fill_all([two_b], entries(*items), using, answers or {}, chosen).invoices
    return filled


def rows(filled):
    return [row for row, _ in filled.rows]
