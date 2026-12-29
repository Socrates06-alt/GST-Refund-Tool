from datetime import datetime
from io import BytesIO

import pytest
import xlwt
from openpyxl import Workbook

from app.readers.errors import FileError
from app.readers.excel import open_sheets
from tests.samples.workbooks import to_bytes


@pytest.mark.parametrize(
    "content",
    [b"", b"not excel", b"PK\x03\x04 damaged", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" + b"\0" * 600],
)
def test_unreadable_file(content):
    with pytest.raises(FileError) as error:
        open_sheets(content)
    assert error.value.finding.name == "Can't read the file"
    assert error.value.finding.line == "Upload an Excel file without a password"


def test_xlsx():
    book = Workbook()
    book.active.title = "One"
    book.active.append(["0902", None, 12.5])
    book.create_sheet("Two")
    assert open_sheets(to_bytes(book)) == {"One": [("0902", None, 12.5)], "Two": []}


def test_old_xls():
    book = xlwt.Workbook()
    sheet = book.add_sheet("One")
    sheet.write(0, 0, "0902")
    sheet.write(0, 1, 12.5)
    sheet.write(0, 2, datetime(2025, 3, 4), xlwt.easyxf(num_format_str="DD/MM/YYYY"))
    file = BytesIO()
    book.save(file)
    assert open_sheets(file.getvalue()) == {"One": [["0902", 12.5, datetime(2025, 3, 4)]]}
