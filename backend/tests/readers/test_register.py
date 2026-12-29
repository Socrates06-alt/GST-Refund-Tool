from dataclasses import replace
from datetime import date
from decimal import Decimal as D

import pytest

from app.core.money import add_up
from app.readers.errors import FileError
from app.readers.excel import open_sheets
from app.readers.register import group_items, read_register
from tests.samples import workbooks as samples

ITEMS = samples.march().items


def read(book):
    return read_register(open_sheets(samples.to_bytes(book)))


def test_items_add_up_to_the_grand_total():
    register = read(samples.register(ITEMS))
    assert len(register.items) == len(ITEMS)
    assert add_up(*(item.value for item in register.items)) == register.grand_total == D("83200")


def test_an_item():
    item = read(samples.register(ITEMS)).items[2]
    assert (item.row, item.number, item.date) == (5, "NS/2215", date(2025, 3, 4))
    assert (item.party, item.gstin) == samples.NORTHGATE
    assert (item.item, item.group, item.hsn) == ("SOLE MOULD", "Fixed Asset", "84804900")
    assert (item.value, item.cgst, item.cgst_rate) == (D("5000"), D("450"), D("9"))


def test_both_layouts_give_the_same():
    assert read(samples.register(ITEMS)).items == read(samples.register(ITEMS, short=True)).items


def test_without_rate_columns():
    book = samples.register(ITEMS)
    for column in (20, 18, 16):
        book.active.delete_cols(column)
    item = read(book).items[0]
    assert (item.cgst, item.cgst_rate) == (D("4338"), None)


def test_missing_columns():
    book = samples.register(ITEMS)
    book.active["L2"] = "Code"
    with pytest.raises(FileError) as error:
        read(book)
    assert error.value.finding.line == "The file needs HSN Code"


def test_the_same_file_is_recognised():
    first = read(samples.register(ITEMS)).fingerprint
    assert read(samples.register(ITEMS)).fingerprint == first
    assert read(samples.register(reversed(ITEMS))).fingerprint == first
    assert read(samples.register(ITEMS[1:])).fingerprint != first
    assert read(samples.register([*ITEMS, ITEMS[0]])).fingerprint != first


def test_a_supplier_named_total_is_kept():
    item = replace(ITEMS[0], supplier=("Grand Total", samples.NORTHGATE[1]))
    assert len(read(samples.register([item])).items) == 1


def test_hidden_characters_are_removed():
    book = samples.register([replace(ITEMS[0], group="_x0004_ Primary")])
    assert read(book).items[0].group == "Primary"


def group(*items):
    return group_items(read(samples.register(items)).items)


def test_items_of_one_invoice_are_added_up():
    entries, _ = group(*ITEMS)
    assert [(e.number, len(e.items), e.value) for e in entries] == [
        ("NS/2207", 1, D("48200")),
        ("NS/2215", 2, D("10000")),
        ("KA 5481", 1, D("25000")),
    ]
    assert entries[1].cgst == D("750.00")


def test_the_same_number_in_another_year_is_another_invoice():
    entries, _ = group(ITEMS[0], replace(ITEMS[0], date="4-Apr-25"))
    assert [e.year for e in entries] == ["2024-25", "2025-26"]


def test_items_with_different_dates():
    entries, _ = group(ITEMS[0], replace(ITEMS[0], date="5-Mar-25"))
    assert len(entries) == 1
    assert entries[0].date is None


def test_items_without_a_gstin_are_kept_aside():
    first = replace(ITEMS[0], supplier=("Unknown One", ""))
    second = replace(ITEMS[0], supplier=("Unknown Two", ""))
    entries, aside = group(first, second, ITEMS[0])
    assert len(entries) == 1
    assert [e.items[0].party for e in aside] == ["Unknown One", "Unknown Two"]


def test_headings_repeated_lower_down_hide_nothing():
    book = samples.register(ITEMS)
    headings = [cell.value for cell in book.active[2]]
    book.active.insert_rows(5)
    for column, heading in enumerate(headings, start=1):
        book.active.cell(5, column, heading)
    register = read(book)
    assert add_up(*(item.value for item in register.items)) == register.grand_total
