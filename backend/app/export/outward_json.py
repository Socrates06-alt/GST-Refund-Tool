"""A document of the outward side as the utility writes it in the JSON."""

from app.core.dates import write_date
from app.export.json_file import Entry, Layout
from app.outward.review.sheet import SheetInvoice

OUTWARD_JSON = Layout(
    type="odtype",
    rows="ohsn",
    columns={
        "hnum": "hsn",
        "txRt": "rate",
        "txVal": "value",
        "iamt": "igst",
        "samt": "sgst",  # before CGST, as the utility has it on this side
        "camt": "cgst",
        "cess": "cess",
    },
    may_be_blank=("igst", "cgst", "sgst", "cess"),
    added_up=("txVal", "iamt", "samt", "camt", "cess"),
)


def as_entry(invoice: SheetInvoice) -> Entry:
    """Only for a document without errors, with at least one row that isn't left out."""
    rows = invoice.used_rows
    values = {
        "ostype": str(invoice.supply_type),
        "odtype": str(invoice.document_type),
        "oinum": invoice.number.upper(),
        "oidt": write_date(invoice.date),
        "ohsn": [OUTWARD_JSON.write_row(row) for row in rows],
    }
    return Entry(values, len(rows))
