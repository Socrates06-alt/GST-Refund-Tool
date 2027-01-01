from dataclasses import replace
from datetime import date

import pytest

from app.readers.errors import FileError
from app.readers.excel import open_sheets
from app.readers.register import SALES_HEADINGS, group_sales, read_register
from tests.samples import sales as samples
from tests.samples import workbooks

MARCH = samples.march()


def read(book):
    return read_register(open_sheets(workbooks.to_bytes(book)), SALES_HEADINGS)


def test_the_number_is_the_vouchers():
    found = read(samples.sales_register(MARCH))
    assert [(item.number, item.date, item.item) for item in found.items[:2]] == [
        ("SF/101", date(2025, 3, 4), "SANDAL A"),
        ("SF/101", date(2025, 3, 4), "SANDAL B"),
    ]
    assert sum(item.value for item in found.items) == found.grand_total == 11500
    assert found.unread == ()


def test_lines_are_grouped_by_number_and_year():
    """Whatever GSTIN the line has, as it's the client's own number."""
    again = replace(MARCH[0], date="04-04-2025")
    other_gstin = replace(MARCH[0], buyer=samples.BIRCH)
    entries = group_sales(read(samples.sales_register([*MARCH, again, other_gstin])).items)
    assert [(e.number, e.year, len(e.items)) for e in entries] == [
        ("SF/101", "2024-25", 8), ("SF/102", "2024-25", 1), ("SF/103", "2024-25", 1),
        ("SF/101", "2025-26", 4)]  # fmt: skip


def test_lines_that_cant_be_matched():
    items = read(samples.sales_register(MARCH)).items
    items = [replace(items[0], number=""), replace(items[1], date=None)]
    assert group_sales(items) == []


def test_hidden_characters_in_a_group():
    line = replace(samples.SANDAL_A, group="_x0004_ Primary", name=" SANDAL   A")
    [item] = read(samples.sales_register([replace(MARCH[2], lines=(line,))])).items
    assert (item.group, item.item) == ("Primary", "SANDAL A")


def test_a_missing_column():
    book = samples.sales_register(MARCH)
    for cell in book.active[2]:
        if cell.value == "Voucher No":
            cell.value = "Bill"
    with pytest.raises(FileError, match="Columns missing: The file needs Voucher No"):
        read(book)
