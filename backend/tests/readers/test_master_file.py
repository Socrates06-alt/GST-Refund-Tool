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


def test_an_empty_master_is_fine():
    assert read([]) == ()


def test_missing_columns():
    book = samples.master([])
    book.active["C1"] = book.active["D1"] = None
    with pytest.raises(FileError) as error:
        read_master(samples.to_bytes(book))
    assert error.value.finding.line == "The file needs HSN and Category"
