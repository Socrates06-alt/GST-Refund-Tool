import json
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest

from app.core.dates import Month
from app.core.document_type import DocumentType
from app.readers import gstr1
from app.readers.errors import FileError
from app.readers.gstr1 import OtherTable, is_gstr_1_file, read_gstr_1
from tests.samples import sales as samples
from tests.samples import workbooks
from tests.samples.sales import ASTER, BIRCH, CASH, Line, Sale

MARCH = samples.march()
NOTE = Sale(ASTER, "CN/1", "20-03-2025", (samples.SANDAL_A,), kind="C")


def read(*sales, **others):
    return read_gstr_1(samples.to_json(samples.gstr_1(sales, **others)))


def test_every_document_and_total():
    found = read(*MARCH, NOTE)
    assert (found.month, found.gstin) == (Month(2025, 3), workbooks.CLIENT)
    assert [(d.section, d.type, d.number, d.gstin) for d in found.documents] == [
        ("b2b", DocumentType.INVOICE, "SF/101", ASTER[1]),
        ("b2b", DocumentType.INVOICE, "SF/102", samples.CEDAR[1]),
        ("b2b", DocumentType.INVOICE, "SF/103", BIRCH[1]),
        ("cdnr", DocumentType.CREDIT_NOTE, "CN/1", ASTER[1]),
    ]
    first = found.documents[0]
    assert first.date == date(2025, 3, 4)
    assert [(one.rate, one.value, one.cgst) for one in first.lines] == [
        (12, 3000, 180), (18, 1500, 135)]  # fmt: skip
    assert sum(one.value for d in found.documents for one in d.lines) == 4500 + 5000 + 2000 + 1000
    assert (found.small, found.others, found.unread) == ([], [], [])


def test_a_missing_tax_and_0_read_as_nothing():
    made = samples.gstr_1(MARCH[:1])
    line = made["b2b"][0]["inv"][0]["itms"][0]["itm_det"]
    assert "iamt" not in line
    [without] = read_gstr_1(samples.to_json(made)).documents
    line["iamt"] = 0
    [with_zero] = read_gstr_1(samples.to_json(made)).documents
    assert [(one.igst or 0, one.cgst) for one in without.lines] == [
        (one.igst or 0, one.cgst) for one in with_zero.lines
    ]


def test_amounts_are_exact():
    made = samples.gstr_1(MARCH[2:])
    made["b2b"][0]["inv"][0]["itms"][0]["itm_det"]["txval"] = 1234567.1
    [document] = read_gstr_1(samples.to_json(made)).documents
    assert document.lines[0].value == Decimal("1234567.10")


def test_sales_without_a_gstin():
    large = Sale(CASH, "SF/9", "08-03-2025", (samples.SANDAL_A,), igst=True, place="29")
    note = replace(large, number="CN/2", kind="D")
    export = replace(note, number="CN/3", type="EXPWP")
    found = read(large, note, export, totals=[samples.small(5000, 12), samples.small(-20, 5)])
    assert [(d.section, d.type, d.number) for d in found.documents] == [
        ("b2cl", DocumentType.INVOICE, "SF/9"),
        ("cdnur", DocumentType.DEBIT_NOTE, "CN/2"),
    ]
    assert found.others == [OtherTable("Notes on exports", 1, Decimal(1000))]
    assert [(t.rate, t.value, t.cgst, t.place) for t in found.small] == [
        (12, 5000, 300, "32"), (5, -20, Decimal("-0.5"), "32")]  # fmt: skip


def test_what_1a_has_no_place_for_is_only_counted():
    sez = replace(MARCH[0], number="SF/7", type="SEWP", igst=True)
    strange = replace(MARCH[0], number="SF/6", type="X")
    reverse = replace(MARCH[0], number="SF/8", reverse_charge="Y")
    found = read(*MARCH, sez, strange, reverse, **samples.other_tables())
    assert len(found.documents) == len(MARCH)
    assert {(t.name, t.documents, t.value) for t in found.others} == {
        ("SEZ", 1, 4500), ("Invoice type X", 1, 4500), ("Reverse charge sales", 1, 4500),
        ("Exports", 1, 1000), ("Nil-rated, exempt and non-GST", 1, 300), ("Advances", 1, 400),
        ("Amended B2B invoices", 1, 700), ("Amended B2B notes", 1, 700), ("Table supnew", 1, 700),
    }  # fmt: skip
    assert [(a.section, a.gstin, a.number, a.date) for a in found.amendments] == [
        ("b2ba", ASTER[1], "SF/90", date(2025, 2, 10)),
        ("cdnra", BIRCH[1], "CN/9", date(2025, 2, 11)),
    ]


def test_the_summaries_arent_counted_as_sales():
    made = samples.gstr_1()
    made["hsn"]["data"] = [{"hsn_sc": "6402", "txval": 9, "rt": 12}]
    assert read_gstr_1(samples.to_json(made)).others == []


def test_what_cant_be_read_is_listed():
    made = samples.gstr_1([MARCH[2], NOTE])
    made["b2b"][0]["inv"][0]["idt"] = "31-02-2025"
    made["cdnr"][0]["nt"][0]["ntty"] = "Z"
    made["cdnr"][0]["nt"][0]["itms"][0]["itm_det"]["txval"] = "much"
    found = read_gstr_1(samples.to_json(made))
    assert [(c.sheet, c.row, c.column, c.text) for c in found.unread] == [
        ("B2B", 1, "Date", "31-02-2025"), ("B2B notes", 2, "Type of Document", "Z"),
        ("B2B notes", 2, "Taxable Value", "much")]  # fmt: skip
    assert (found.documents[0].date, found.documents[1].type) == (None, None)
    assert found.documents[1].lines[0].value is None


def test_a_note_entered_with_a_minus_sign():
    made = samples.gstr_1([NOTE])
    made["cdnr"][0]["nt"][0]["itms"][0]["itm_det"] |= {"txval": -1000, "camt": -60, "samt": -60}
    [note] = read_gstr_1(samples.to_json(made)).documents
    assert (note.lines[0].value, note.lines[0].cgst) == (1000, 60)


def test_the_portals_zip():
    alone = samples.to_json(samples.gstr_1(MARCH))
    assert read_gstr_1(samples.to_zip(alone)) == read_gstr_1(alone)
    halves = [samples.to_json(samples.gstr_1(part)) for part in (MARCH[:1], MARCH[1:])]
    assert read_gstr_1(samples.to_zip(*halves)).documents == read_gstr_1(alone).documents
    with_more = samples.to_zip(alone, b"[1]")
    assert read_gstr_1(with_more) == read_gstr_1(alone)


def test_which_files_are_json():
    made = samples.to_json(samples.gstr_1())
    assert is_gstr_1_file(made)
    assert is_gstr_1_file(b"\xef\xbb\xbf \n" + made)
    assert is_gstr_1_file(samples.to_zip(made))
    assert not is_gstr_1_file(workbooks.to_bytes(workbooks.gstr_2b()))
    assert not is_gstr_1_file(b"PK but damaged")
    assert not is_gstr_1_file(b"anything else")


TWO_B = {"chksum": "", "data": {"gstin": workbooks.CLIENT, "rtnprd": "032025", "docdata": {}}}
THREE_B = {"gstin": workbooks.CLIENT, "ret_period": "032025", "sup_details": {}}
GOOD = samples.to_json(samples.gstr_1(MARCH))


@pytest.mark.parametrize("content, expected", [
    (samples.to_json(TWO_B), "Not a GSTR-1"),
    (samples.to_json(THREE_B), "Not a GSTR-1"),
    (b"[]", "Not a GSTR-1"),
    (samples.to_zip(), "Not a GSTR-1"),
    (samples.to_zip(GOOD, name="{}.txt"), "Not a GSTR-1"),
    (samples.to_zip(GOOD, samples.to_json(samples.gstr_1(month="022025"))), "Not a GSTR-1"),
    (samples.to_json(samples.gstr_1(MARCH, filed=None)), "Not filed yet"),
    (GOOD[:-9], "Can't read the file"),
    (samples.to_zip(GOOD[:-9]), "Can't read the file"),
    (samples.to_zip(GOOD)[:-30], "Can't read the file"),
    (b'{"a":' * 100000, "Can't read the file"),
])  # fmt: skip
def test_a_file_that_cant_be_used(content, expected):
    with pytest.raises(FileError, match=expected):
        read_gstr_1(content)


def test_a_zip_too_big_once_opened(monkeypatch):
    monkeypatch.setattr(gstr1, "MOST_OPENED", 100)
    with pytest.raises(FileError, match="Can't read the file"):
        read_gstr_1(samples.to_zip(GOOD))


def test_the_register_adds_up_to_gstr_1():
    """Else the tests that use both would prove nothing."""
    documents = read(*MARCH).documents
    for sale, document in zip(MARCH, documents, strict=True):
        assert sum(one.value for one in document.lines) == sum(line.amount for line in sale.lines)


def test_the_names_are_the_portals():
    made = json.loads(GOOD)
    assert set(made) == {
        "gstin",
        "fp",
        "filing_typ",
        "gt",
        "cur_gt",
        "fil_dt",
        "b2b",
        "hsn",
        "doc_issue",
    }
    invoice = made["b2b"][0]["inv"][0]
    assert {"inum", "idt", "val", "inv_typ", "rchrg", "pos", "itms"} <= set(invoice)
    assert set(invoice["itms"][0]["itm_det"]) == {"txval", "rt", "camt", "samt", "csamt"}


def test_a_line_with_no_rate():
    made = Sale(BIRCH, "SF/1", "06-03-2025", (Line("A", "6402", 100, 0),))
    [document] = read(made).documents
    assert (document.lines[0].rate, document.lines[0].value) == (0, 100)


def test_the_hsn_summary():
    lines = [("640299", 12, 1000), ("640299", 18, 50.5), ("4202", 18, -20), ("0401", 0, 900)]
    made = samples.gstr_1(hsn=samples.hsn_summary(lines))
    # What's only at 0% isn't in 1A
    assert read_gstr_1(samples.to_json(made)).by_hsn == {
        "640299": Decimal("1050.5"),
        "4202": Decimal(-20),
    }


def test_the_hsn_summary_with_b2b_and_b2c_apart():
    b2b, b2c = (samples.hsn_summary([("640299", 12, value)])["data"] for value in (1000, 200))
    made = samples.gstr_1(hsn={"flag": "N", "hsn_b2b": b2b, "hsn_b2c": b2c})
    assert read_gstr_1(samples.to_json(made)).by_hsn == {"640299": Decimal(1200)}
