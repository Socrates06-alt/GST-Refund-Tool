from dataclasses import replace
from datetime import date
from decimal import Decimal as D

import pytest

from app.core.dates import Month
from app.core.document_type import DocumentType
from app.core.money import add_up
from app.readers.errors import FileError
from app.readers.excel import open_sheets
from app.readers.gstr_2b import read_gstr_2b
from tests.samples import workbooks as samples

MARCH = samples.march()
NAME = f"032025_{samples.CLIENT}_GSTR2B_15122026_1.xlsx"


def read(book, name=NAME):
    return read_gstr_2b(open_sheets(samples.to_bytes(book)), name)


def whole():
    return samples.gstr_2b(MARCH.invoices, MARCH.notes)


def finding(book, name=NAME):
    with pytest.raises(FileError) as error:
        read(book, name)
    return error.value.finding.name, error.value.finding.line


def test_every_document_and_total_is_read():
    result = read(whole())
    assert len(result.documents) == len(MARCH.invoices) + len(MARCH.notes)
    assert add_up(*(d.value for d in result.documents)) == D("92700.00")
    assert add_up(*(d.igst for d in result.documents)) == D("4500.00")
    assert add_up(*(d.cgst for d in result.documents)) == D("5378.00")
    assert result.unread == ()


def test_an_invoice():
    first = read(whole()).documents[0]
    assert (first.sheet, first.row) == ("B2B", 7)
    assert (first.name, first.gstin) == samples.NORTHGATE
    assert (first.number, first.date) == ("NS/2207", date(2025, 3, 4))
    assert (first.type, first.invoice_type) == (DocumentType.INVOICE, "Regular")
    assert (first.value, first.cgst, first.sgst) == (D("48200"), D("4338"), D("4338"))
    assert first.reverse_charge is False
    assert first.itc_available is True


def test_reverse_charge_and_no_itc():
    unusual = replace(MARCH.invoices[0], reverse_charge="Yes", itc="No")
    document = read(samples.gstr_2b([unusual])).documents[0]
    assert document.reverse_charge is True
    assert document.itc_available is False


def test_notes():
    credit = MARCH.notes[0]
    declared = replace(credit, reduced="Yes", reduction=(0, 45, 45, 0))
    debit = replace(credit, note_type="Debit Note")
    result = read(samples.gstr_2b(notes=[credit, declared, debit])).documents
    assert [d.type for d in result] == [
        DocumentType.CREDIT_NOTE,
        DocumentType.CREDIT_NOTE,
        DocumentType.DEBIT_NOTE,
    ]
    # NA is different from 0: nothing was declared
    assert [d.declared_reduction for d in result] == [None, D("90.00"), None]
    # The note's own tax, not the declared one
    assert result[1].cgst == D("90.00")


def test_moving_or_adding_a_column_changes_nothing():
    book = whole()
    expected = read(whole()).documents
    for sheet in (book["B2B"], book["B2B-CDNR"]):
        for merged in list(sheet.merged_cells.ranges):
            sheet.unmerge_cells(str(merged))
        sheet.insert_cols(1)
        sheet["A5"] = "Serial number"
        last = sheet.max_column + 1
        for row in range(5, sheet.max_row + 1):  # Trade/Legal name goes to the end
            sheet.cell(row, last, sheet.cell(row, 3).value)
        sheet.delete_cols(3)
    assert read(book).documents == expected


def test_month_and_gstin_from_read_me():
    result = read(samples.gstr_2b(period=("November", "2024-25")), "any name.xlsx")
    assert (result.month, result.gstin) == (Month(2024, 11), samples.CLIENT)


def test_month_and_gstin_from_the_file_name():
    result = read(samples.gstr_2b(period=None))
    assert (result.month, result.gstin) == (Month(2025, 3), samples.CLIENT)


def test_no_month_or_gstin_anywhere():
    book = samples.gstr_2b(period=None)
    portal = "Upload the 2B as downloaded from the portal"
    assert finding(book, "march.xlsx") == ("Can't tell the month", portal)
    assert finding(book, "032025.xlsx") == ("Can't tell the GSTIN", portal)


def test_the_suppliers_period_is_never_the_month():
    # The made-up invoices all say Jan'25 as the supplier's period
    assert read(whole()).month == Month(2025, 3)


def test_an_empty_notes_sheet_is_fine():
    assert read(samples.gstr_2b(MARCH.invoices)).documents[-1].sheet == "B2B"
    assert read(samples.gstr_2b()).documents == ()


@pytest.mark.parametrize("sheet", ["B2B", "B2B-CDNR"])
def test_a_missing_sheet(sheet):
    book = whole()
    del book[sheet]
    line = f"Upload the full file. This one has no {sheet} sheet"
    assert finding(book) == ("Sheet missing", line)


def test_missing_columns():
    book = whole()
    book["B2B"]["I5"] = book["B2B"]["H5"] = "Something else"
    line = "The file needs Supply Attract Reverse Charge and Taxable Value"
    assert finding(book) == ("Columns missing", line)


def test_unread_cells_are_listed():
    book = whole()
    book["B2B"]["E7"] = "31/02/2025"
    book["B2B"]["J8"] = "abc"
    book["B2B-CDNR"]["D7"] = "Some note"
    result = read(book)
    assert [(c.sheet, c.row, c.column, c.text) for c in result.unread] == [
        ("B2B", 7, "Invoice Date", "31/02/2025"),
        ("B2B", 8, "Tax Amount, Integrated Tax", "abc"),
        ("B2B-CDNR", 7, "Note type", "Some note"),
    ]
    assert result.documents[0].date is None
    assert result.documents[1].igst is None


def test_other_sheets_are_counted():
    book = whole()
    book["B2B(Rejected)"].append(MARCH.invoices[0].as_row())
    samples.add_amendments(book, [("NS/2100", "05/02/2025", samples.NORTHGATE)])
    result = read(book)
    assert result.other_sheets == {"B2B(Rejected)": 1, "B2BA": 1}
    assert len(result.documents) == 5
    [amended] = result.amendments
    assert (amended.number, amended.date) == ("NS/2100", date(2025, 2, 5))
    assert amended.gstin == samples.NORTHGATE[1]


def test_an_empty_amendments_sheet_has_none():
    book = whole()
    samples.add_amendments(book, [])
    result = read(book)
    assert result.other_sheets == {}
    assert result.amendments == ()
