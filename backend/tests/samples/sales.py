"""Makes made-up files of the outward side: a GSTR-1, alone or in the portal's ZIP, and a register.

The names in the JSON are the portal's. Nothing else here comes from a client.
"""

import json
import zipfile
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from decimal import Decimal
from functools import cache
from io import BytesIO

from openpyxl import Workbook

from app.core.dates import Month
from tests.samples.workbooks import CLIENT, Item, make_gstin, register, to_bytes

ASTER = ("Aster Footwear", make_gstin("32", "E", 11))
BIRCH = ("Birch Stores", make_gstin("32", "F", 12))
CEDAR = ("Cedar Trading", make_gstin("29", "G", 13))  # in another state
CASH = ("Cash", "")

MARCH = Month(2025, 3)
INVOICE, CREDIT, DEBIT = "invoice", "C", "D"


@dataclass(frozen=True)
class Line:
    """One item on a bill."""

    name: str
    hsn: str
    amount: float
    rate: float
    group: str = "GENTS"


@dataclass(frozen=True)
class Sale:
    buyer: tuple[str, str]
    number: str
    date: str  # as in GSTR-1, dd-mm-yyyy
    lines: Sequence[Line]
    igst: bool = False
    cess: float = 0  # on the whole bill
    kind: str = INVOICE
    type: str = "R"
    reverse_charge: str = "N"
    place: str = "32"

    @property
    def rates(self) -> list[dict]:
        """One line for each rate, as GSTR-1 has it."""
        found = {}
        for line in self.lines:
            found[line.rate] = found.get(line.rate, Decimal(0)) + Decimal(str(line.amount))
        cess = {"csamt": self.cess} if self.cess else {}
        return [amounts(float(value), rate, igst=self.igst) | cess for rate, value in found.items()]


def amounts(value: float, rate: float, *, igst: bool = False) -> dict:
    """A tax that doesn't apply isn't there at all, as in most of the real file."""
    tax = round(value * rate / 100, 2)
    half = round(value * rate / 200 + 1e-9, 2)
    taxes = {"iamt": tax} if igst else {"camt": half, "samt": half}
    return {"txval": value, "rt": rate} | (taxes if rate else {})


def _items(sale: Sale) -> list[dict]:
    return [
        {"num": int(line["rt"] * 100 + 1), "itm_det": line | {"csamt": line.get("csamt", 0)}}
        for line in sale.rates
    ]


def _value(sale: Sale) -> float:
    names = ("txval", "iamt", "camt", "samt", "csamt")
    return round(sum(line.get(name, 0) for line in sale.rates for name in names), 2)


def small(value: float, rate: float, *, igst: bool = False) -> dict:
    """A total of the sales to buyers without a GSTIN."""
    place = {"pos": "29", "sply_ty": "INTER"} if igst else {"pos": "32", "sply_ty": "INTRA"}
    return {"typ": "OE"} | place | amounts(value, rate, igst=igst)


def gstr_1(
    sales: Iterable[Sale] = (),
    totals: Iterable[dict] = (),
    *,
    gstin: str = CLIENT,
    month: str = "032025",
    filed: str | None = "11-04-2025",
    **others: object,
) -> dict:
    """The JSON as a dictionary. `others` are more tables, by the portal's names."""
    made = {"gstin": gstin, "fp": month, "filing_typ": "M", "gt": 0, "cur_gt": 0}
    if filed:
        made["fil_dt"] = filed
    b2b, cdnr, b2cl, cdnur = {}, {}, {}, []
    for sale in sales:
        about = {"val": _value(sale), "itms": _items(sale)}
        with_type = {
            "inv_typ": sale.type, "rchrg": sale.reverse_charge, "pos": sale.place,
            "flag": "U", "chksum": "0" * 64,
        }  # fmt: skip
        if sale.kind == INVOICE:
            own = {"inum": sale.number, "idt": sale.date}
        else:
            own = {"nt_num": sale.number, "nt_dt": sale.date, "ntty": sale.kind}
        if sale.buyer[1]:
            group = b2b if sale.kind == INVOICE else cdnr
            group.setdefault(sale.buyer[1], []).append(own | with_type | about)
        elif sale.kind == INVOICE:
            b2cl.setdefault(sale.place, []).append(own | about)
        else:
            typ = "B2CL" if sale.type == "R" else sale.type
            cdnur.append({"typ": typ, "pos": sale.place} | own | about)
    tables = {
        "b2b": [{"ctin": ctin, "cfs": "Y", "inv": inv} for ctin, inv in b2b.items()],
        "cdnr": [{"ctin": ctin, "cfs": "Y", "nt": nt} for ctin, nt in cdnr.items()],
        "b2cl": [{"pos": pos, "inv": inv} for pos, inv in b2cl.items()],
        "cdnur": cdnur,
        "b2cs": list(totals),
    }
    made |= {name: table for name, table in tables.items() if table}
    return made | {
        "hsn": hsn_summary(()),
        "doc_issue": {"flag": "N", "chksum": "0" * 64, "doc_det": []},
    } | others  # fmt: skip


def hsn_summary(lines: Iterable[tuple[str, float, float]]) -> dict:
    """Each line has an HSN, its rate and its value."""
    data = [{"num": n, "hsn_sc": hsn, "desc": "", "uqc": "PRS", "qty": 1, **amounts(value, rate)}
            for n, (hsn, rate, value) in enumerate(lines, start=1)]  # fmt: skip
    return {"flag": "N", "chksum": "0" * 64, "data": data}


def to_json(made: object) -> bytes:
    return json.dumps(made).encode()


def to_zip(*files: bytes, name: str = "returns_R1_{}.json") -> bytes:
    file = BytesIO()
    with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as archive:
        for place, content in enumerate(files, start=1):
            archive.writestr(name.format(place), content)
    return file.getvalue()


def sales_items(sales: Iterable[Sale]) -> list[Item]:
    """The lines of the register. Notes aren't in it, as in the real one."""
    return [
        Item(sale.buyer, sale.number, sale.date, line.name, line.hsn, line.amount, line.rate,
             igst=sale.igst, group=line.group)
        for sale in sales
        if sale.kind == INVOICE
        for line in sale.lines
    ]  # fmt: skip


def sales_register(sales: Iterable[Sale]) -> Workbook:
    """The same columns as a purchase register. The number is under Voucher No."""
    return as_sales(register(sales_items(sales)))


def as_sales(book: Workbook) -> Workbook:
    sheet = book.active
    sheet.title = "GSTSalesRegister"
    sheet["A1"] = "Sales Register"
    places = {cell.value: cell.column for cell in sheet[2]}
    for row in range(3, sheet.max_row):  # without the grand total
        sheet.cell(row, places["Voucher No"]).value = sheet.cell(row, places["Inv/Ref No"]).value
        for name in ("Inv/Ref No", "Inv/Ref Date"):
            sheet.cell(row, places[name]).value = None
    return book


# --- One small month ----------------------------------------------------------------------

SANDAL_A = Line("SANDAL A", "640299", 1000, 12)
SANDAL_B = Line("SANDAL B", "640299", 2000, 12)
GLUE = Line("GLUE", "35069190", 500, 18, group="SUNDRY")
SHEET = Line("PLASTIC SHEET", "39201011", 1000, 18, group="SUNDRY")


def march() -> list[Sale]:
    """A small month in which everything agrees with the register, and every HSN is there."""
    return [
        Sale(ASTER, "SF/101", "04-03-2025", (SANDAL_A, SANDAL_B, GLUE, SHEET)),
        Sale(CEDAR, "SF/102", "05-03-2025", (replace(SANDAL_A, amount=5000),), igst=True),
        Sale(BIRCH, "SF/103", "06-03-2025", (SANDAL_B,)),
    ]


def sales_in(month: Month) -> list[Sale]:
    """The same in any month, with numbers of its own, as a number comes once in a year."""
    return [
        replace(
            sale,
            number=sale.number.replace("/1", f"/{month.month}"),
            date=f"{sale.date[:2]}-{month.as_period}",
        )
        for sale in march()
    ]


@cache
def files_of(month: Month = MARCH, gstin: str = CLIENT) -> dict[str, bytes]:
    """The outward files of a month with nothing to correct, by name."""
    sales = sales_in(month)
    return {
        f"returns_{month.as_claim}_R1.json": to_json(
            gstr_1(sales, gstin=gstin, month=month.as_claim)
        ),
        "sales.xlsx": to_bytes(sales_register(sales)),
    }


def other_tables() -> dict:
    """The tables that are only listed, in the portal's layout."""
    line = {"num": 1, "itm_det": {"txval": 700, "rt": 12, "iamt": 84, "csamt": 0}}
    return {
        "exp": [{"exp_typ": "WPAY", "inv": [
            {"inum": "EX/1", "idt": "07-03-2025", "val": 1120, "sbnum": "", "sbdt": "",
             "itms": [{"txval": 1000, "rt": 12, "iamt": 120, "csamt": 0}]}]}],
        "nil": {"inv": [
            {"sply_ty": "INTRAB2B", "expt_amt": 300, "nil_amt": 0, "ngsup_amt": 0},
            {"sply_ty": "INTRB2C", "expt_amt": 0, "nil_amt": 0, "ngsup_amt": 0}]},
        "at": [{"pos": "32", "sply_ty": "INTRA",
                "itms": [{"rt": 12, "ad_amt": 400, "camt": 24, "samt": 24, "csamt": 0}]}],
        "b2ba": [{"ctin": ASTER[1], "inv": [
            {"oinum": "SF/90", "oidt": "10-02-2025", "inum": "SF/90", "idt": "10-02-2025",
             "val": 784, "itms": [line]}]}],
        "cdnra": [{"ctin": BIRCH[1], "nt": [
            {"ont_num": "CN/9", "ont_dt": "11-02-2025", "nt_num": "CN/9", "nt_dt": "11-02-2025",
             "ntty": "C", "val": 784, "itms": [line]}]}],
        "supnew": [{"what": 1, "itms": [line]}],
    }  # fmt: skip
