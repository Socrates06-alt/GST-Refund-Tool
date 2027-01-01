"""The JSON's layout, exact amounts and splitting, without a database."""

import json
from dataclasses import replace
from datetime import date
from decimal import Decimal as D

import pytest

from app.core.dates import Month
from app.core.finding import Refused
from app.export import json_file
from app.export.inward_json import INWARD_JSON, as_entry
from app.export.json_file import MAX_ROWS, Entry, Heading, make_statements, split, write_json
from app.export.reversals import FIELDS, read_reversals
from tests.export import utility
from tests.inward.common import CREDIT, MARCH, invoice, item, master, sheet
from tests.samples.workbooks import CLIENT

TODAY = date(2025, 6, 15)
NO_REVERSALS = read_reversals(dict.fromkeys(FIELDS, "0"))


def heading(reversals=NO_REVERSALS):
    return Heading(CLIENT, Month(2025, 2), MARCH, reversals)


def check_against_sheet(statements, invoices):
    kept = [(one.document_type, one.rows) for one in invoices]
    json_file.check_against_sheet(statements, INWARD_JSON, kept)


def made(*invoices):
    statements = make_statements(heading(), map(as_entry, invoices))
    check_against_sheet(statements, invoices)
    return [statement.content for statement in statements]


def numbered(number, **more):
    return sheet(invoice(f"A/{number}", **more), item(f"A/{number}"))


def test_the_layout():
    split_one = sheet(
        invoice("sf-7", 15000, 2250),
        item("sf-7", 10000, 18, hsn="640620"),
        item("sf-7", 5000, 9, hsn="640610"),
        using=master(("640620", "Inputs"), ("640610", "Inputs")),
    )
    [content] = made(split_one)
    found = json.loads(content)
    assert list(found) == [
        "gstin", "fromFp", "toFp", "refundRsn", "version", "rvslData", "stmt01A",
    ]  # fmt: skip
    assert (found["fromFp"], found["toFp"]) == ("022025", "032025")
    zeros = {"tolIGST": "0.00", "tolCGST": "0.00", "tolSGST": "0.00", "tolCess": "0.00"}
    assert found["rvslData"] == {"rvslCGST": zeros, "rvslOthr": zeros}
    [one] = found["stmt01A"]
    assert one == {
        "sno": "1",
        "istype": "Inward Supplies from Registered Persons",
        "stin": split_one.gstin,
        "supNm": split_one.name.upper(),
        "idtype": "Invoice/Bill of Entry",
        "inum": "SF-7",
        "idt": "04-03-2025",
        "rtnprd2B": "03-2025",
        "hsn": one["hsn"],
    }
    assert one["hsn"][0] == {
        "hnum": "640620", "txRt": 18, "txVal": 10000, "iamt": 0, "camt": 900, "samt": 900,
        "cess": 0, "ttaxpd": 1800, "catgry": "Inputs", "itcavl": "No", "itcelg": "Yes",
        "itcamt": 1800,
    }  # fmt: skip
    assert [row["txVal"] for row in one["hsn"]] == [10000, 5000]


def test_it_is_written_as_the_utility_writes_it():
    credit = sheet(invoice("CN/1", 1000.5, 180.1, type=CREDIT, sheet="B2B-CDNR"))
    credit.rows[0].hsn, credit.rows[0].category, credit.rows[0].rate = "640620", "Inputs", D(18)
    credit.rows[0].blocked, credit.rows[0].eligible = "No", "Yes"
    credit.rows[0].eligible_itc = credit.rows[0].total_tax
    [content] = made(numbered(1), numbered(2), credit)
    assert content.decode() == utility.written_by_utility(utility.read(content))
    assert utility.errors(utility.read(content), TODAY) == []


def test_a_port_code_only_if_there_is_one():
    [content] = made(replace(numbered(1), port_code="incok1"))
    assert json.loads(content)["stmt01A"][0]["portcd"] == "INCOK1"


@pytest.mark.parametrize(
    "name", ["SHAH & SONS", "A\\B TRADERS", 'SAY "HI"', "മലയാളം STORES", "O'NEIL\\", "TAB\tCO"]
)
def test_symbols_in_a_name_do_no_damage(name):
    [content] = made(replace(numbered(1), name=name))
    assert json.loads(content)["stmt01A"][0]["supNm"] == name.upper()


def test_amounts_stay_exact():
    # An ordinary computer number can't hold this one
    assert write_json(D("999999999999999.99")) == "999999999999999.99"
    assert [write_json(D(n)) for n in ("0.00", "18.00", "2.50", "100", "0.05")] == [
        "0", "18", "2.5", "100", "0.05",
    ]  # fmt: skip


def test_nothing_blank_gets_through():
    one = numbered(1)
    one.rows[0].rate = None
    with pytest.raises(ValueError, match="rate"):
        as_entry(one)


def test_a_difference_from_the_sheet_is_caught():
    one = numbered(1)
    statements = make_statements(heading(), [as_entry(one)])
    one.rows[0].value += D("0.01")
    with pytest.raises(RuntimeError, match="txVal"):
        check_against_sheet(statements, [one])
    with pytest.raises(RuntimeError, match="fewer"):
        check_against_sheet(statements, [one, one])


# --- Splitting ----------------------------------------------------------------------------


def sizes(*rows):
    return [[e.rows for e in group] for group in split([Entry({}, n) for n in rows])]


def test_the_reversals_are_only_in_the_last_file(monkeypatch):
    """Else the portal would take them away once for each file."""
    monkeypatch.setattr("app.export.json_file.split.__defaults__", (1,))
    given = heading(read_reversals(dict.fromkeys(FIELDS, "500")))
    files = make_statements(given, [Entry({}, 1) for _ in range(3)])
    found = [json.loads(file.content)["rvslData"]["rvslCGST"]["tolIGST"] for file in files]
    assert found == ["0.00", "0.00", "500.00"]


def test_split_only_above_the_limit():
    assert MAX_ROWS == 9991
    assert sizes(*[1] * 9991) == [[1] * 9991]
    assert [len(group) for group in sizes(*[1] * 9992)] == [9991, 1]


def test_an_invoice_is_never_cut():
    assert sizes(9990, 2) == [[9990], [2]]
    assert sizes(9990, 1, 3) == [[9990, 1], [3]]


def test_each_file_is_numbered_from_1():
    rows = {"hsn": []}
    statements = make_statements(heading(), [Entry(rows, 5000), Entry(rows, 5000), Entry(rows, 1)])
    numbers = [[i["sno"] for i in json.loads(s.content)["stmt01A"]] for s in statements]
    assert numbers == [["1"], ["1", "2"]]
    assert [(s.invoices, s.rows) for s in statements] == [(1, 5000), (2, 5001)]
    assert all(json.loads(s.content)["gstin"] == CLIENT for s in statements)


# --- Reversals ----------------------------------------------------------------------------


def test_reversals_are_all_needed():
    with pytest.raises(Refused) as refused:
        read_reversals({FIELDS[0]: "0", FIELDS[1]: " "})
    findings = refused.value.findings
    assert {f.name for f in findings} == {"Reversals missing"}
    assert [f.field for f in findings] == list(FIELDS[1:])


@pytest.mark.parametrize("typed", ["abc", "1" + "0" * 15])
def test_a_wrong_reversal(typed):
    with pytest.raises(Refused) as refused:
        read_reversals(dict.fromkeys(FIELDS, "0") | {FIELDS[3]: typed})
    assert [(f.name, f.field) for f in refused.value.findings] == [("Reversal invalid", FIELDS[3])]


def test_reversals_have_two_decimals():
    reversals = read_reversals(dict.fromkeys(FIELDS, "0") | {FIELDS[0]: "1,500", FIELDS[7]: "-2.5"})
    found = reversals.as_json()
    assert (found["rvslCGST"]["tolIGST"], found["rvslOthr"]["tolCess"]) == ("1500.00", "-2.50")
