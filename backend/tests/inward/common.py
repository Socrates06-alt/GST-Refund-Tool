"""Short ways to make 2B invoices, register entries and a master for the tests."""

from dataclasses import asdict
from datetime import date
from decimal import Decimal as D

from app.core.dates import Month
from app.core.document_type import DocumentType
from app.inward.fill import Choices, fill_all
from app.inward.from_2b import DETAIL_SOURCES, TwoBInvoice
from app.inward.review import edit
from app.inward.review.check_invoice import check_invoice
from app.inward.review.context import Context
from app.inward.review.sheet import SheetInvoice, SheetRow
from app.inward.rows import Master
from app.readers.gstr_2b import Document
from app.readers.master import MasterRow
from app.readers.register import Item, group_items
from app.review.fill import numbered
from tests.samples.workbooks import CLIENT, KESTREL, NORTHGATE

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
    chosen = {numbered([two_b.identity])[0]: Choices(**choices)}
    [filled] = fill_all([two_b], entries(*items), using, answers or {}, chosen).invoices
    return filled


def rows(filled):
    return [row for row, _ in filled.rows]


def sheet(two_b, *items, using=SOLES, answers=None, **choices):
    """One filled invoice, as the review works on it. Each row has an id, from 1."""
    filled = fill(two_b, *items, using=using, answers=answers, **choices)
    made = SheetInvoice(
        id=1, identity=list(filled.identity), document_id=1, position=1,
        **asdict(filled.details), sources=dict(DETAIL_SOURCES),
        match=filled.match, register_number=filled.register_number,
        register_value=filled.register_value, register_tax=filled.register_tax,
        totals=filled.totals, old_rates=[rate and str(rate) for rate in filled.old_rates],
        document=(two_b.document, two_b.month),
    )  # fmt: skip
    for number, (row, eligibility) in enumerate(filled.rows, start=1):
        values = asdict(row) | asdict(eligibility)
        values |= {"items": list(row.items), "sources": row.sources | eligibility.sources}
        made.rows.append(SheetRow(id=number, **values))
    return made


def type_amounts(made, value, half, row=0):
    """What the client types from the bill, with CGST and SGST each half of the tax."""
    for name, typed in (("value", value), ("cgst", half), ("sgst", half)):
        edit.change_cell(made, made.rows[row], name, typed, edit.Lookups(SOLES, {}))


def context(using=SOLES, today=date(2025, 6, 15)):
    return Context(CLIENT, MARCH, today, using)


def marks(invoice, *others, using=SOLES):
    return check_invoice(invoice, others, context(using))


def errors(invoice, *others, using=SOLES, row=0):
    return [mark.name for mark in marks(invoice, *others, using=using)[row].errors]
