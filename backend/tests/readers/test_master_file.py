import pytest

from app.readers.errors import FileError
from app.readers.master import read_master
from tests.samples import workbooks as samples


def read(rows):
    return read_master(samples.to_bytes(samples.master(rows))).rows


def test_hsn_and_category_are_put_in_standard_form():
    [row] = read([(samples.NORTHGATE, 640620, "  capital GOODS ")])
    assert (row.name, row.gstin) == samples.NORTHGATE
    assert (row.hsn, row.category) == ("640620", "Capital Goods")


def test_an_unknown_category_is_kept_as_typed():
    [row] = read([(samples.NORTHGATE, 640620, "Raw material")])
    assert row.category == "Raw material"


def test_a_master_with_only_headings():
    with pytest.raises(FileError) as error:
        read([])
    assert error.value.finding.name == "No rows in this file"


def test_a_blank_form_before_the_filled_sheet():
    supplier = (("Aster", "32AAAAA0001A1Z5"), "4819", "Inputs")
    book = samples.master([supplier])
    blank = book.create_sheet("Blank form", 0)
    blank.append([cell.value for cell in book["Master"][1]])
    [row] = read_master(samples.to_bytes(book)).rows
    assert row.hsn == "4819"


def test_missing_columns():
    book = samples.master([])
    book.active["C1"] = book.active["D1"] = None
    with pytest.raises(FileError) as error:
        read_master(samples.to_bytes(book))
    assert error.value.finding.line == "The file needs HSN and Category"
