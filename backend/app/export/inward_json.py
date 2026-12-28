"""An invoice of the inward side as the utility writes it in the JSON."""

from collections.abc import Iterable, Sequence
from decimal import Decimal

from app.core.dates import Month, write_date
from app.core.document_type import DocumentType
from app.core.money import ZERO, add_up
from app.export.json_file import Entry, Statement, read_json
from app.inward.review.sheet import SheetInvoice, SheetRow

# JSON name and the column of 1A, in the utility's order
_ROW = {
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
}
_MAY_BE_BLANK = ("igst", "cgst", "sgst", "cess")
_ADDED_UP = ("txVal", "iamt", "camt", "samt", "cess", "ttaxpd", "itcamt")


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
        "hsn": [_row(row) for row in invoice.rows],
    }
    if not invoice.port_code:
        del values["portcd"]
    return Entry(values, len(invoice.rows))


def _row(row: SheetRow) -> dict:
    values = {}
    for name, column in _ROW.items():
        value = getattr(row, column)
        if value is None:
            if column not in _MAY_BE_BLANK:
                raise ValueError(f"{column} is blank")
            value = ZERO
        values[name] = value if isinstance(value, Decimal) else str(value)
    return values


def check_against_sheet(statements: Iterable[Statement], sheet: Sequence[SheetInvoice]) -> None:
    """Reads the finished files again: each amount must add up to the sheet's."""
    invoices = [one for each in statements for one in read_json(each.content)["stmt01A"]]
    rows = [row for one in invoices for row in one["hsn"]]
    if len(invoices) != len(sheet) or len(rows) != sum(len(one.rows) for one in sheet):
        raise RuntimeError("the JSON has more or fewer rows than the sheet")
    for kind in DocumentType:
        written = [r for one in invoices if one["idtype"] == kind for r in one["hsn"]]
        kept = [r for one in sheet if one.document_type == kind for r in one.rows]
        for name in _ADDED_UP:
            theirs = add_up(*(getattr(row, _ROW[name]) for row in kept))
            if add_up(*(row[name] for row in written)) != theirs:
                raise RuntimeError(f"{name} in the JSON doesn't add up to the sheet")
