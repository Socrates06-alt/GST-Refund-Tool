"""An invoice of the inward side as the utility writes it in the JSON."""

from app.core.dates import Month, write_date
from app.export.json_file import Entry, Layout
from app.inward.review.sheet import SheetInvoice

INWARD_JSON = Layout(
    type="idtype",
    rows="hsn",
    columns={
        "hnum": "hsn",
        "txRt": "rate",
        "txVal": "value",
        "iamt": "igst",
        "camt": "cgst",
        "samt": "sgst",
        "cess": "cess",
        "ttaxpd": "total_tax",
        "catgry": "category",
        "itcavl": "blocked",
        "itcelg": "eligible",
        "itcamt": "eligible_itc",
    },
    may_be_blank=("igst", "cgst", "sgst", "cess"),
    added_up=("txVal", "iamt", "camt", "samt", "cess", "ttaxpd", "itcamt"),
)


def as_entry(invoice: SheetInvoice) -> Entry:
    """Only for an invoice without errors, so nothing the utility needs is blank."""
    values = {
        "istype": invoice.supply_type,
        "stin": invoice.gstin,
        "supNm": invoice.name.upper(),
        "idtype": str(invoice.document_type),
        "inum": invoice.number.upper(),
        "portcd": invoice.port_code.upper(),
        "idt": write_date(invoice.date),
        "rtnprd2B": Month.read(invoice.return_period).as_period,
        "hsn": [INWARD_JSON.write_row(row) for row in invoice.rows],
    }
    if not invoice.port_code:
        del values["portcd"]
    return Entry(values, len(invoice.rows))
