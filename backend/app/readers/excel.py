"""Opens .xlsx and .xls files, and gives every sheet as plain rows."""

from collections.abc import Callable, Sequence
from io import BytesIO

import openpyxl
import xlrd

from app.readers.errors import cannot_read

Row = Sequence[object]
Sheets = dict[str, list[Row]]  # row 1 of the sheet is at place 0

# What Excel shows when a cell is broken
CELL_ERRORS = frozenset(xlrd.error_text_from_code.values()) | {"#GETTING_DATA", "#SPILL!", "#CALC!"}


def open_sheets(content: bytes) -> Sheets:
    reader = _reader_for(content)
    if reader is None:
        raise cannot_read()
    try:
        return reader(content)
    except Exception as error:  # a damaged file can fail in almost any way inside the libraries
        raise cannot_read() from error


def _reader_for(content: bytes) -> Callable[[bytes], Sheets] | None:
    """Goes by what's inside, as the ending of a file name can be wrong."""
    if content.startswith(b"PK"):
        return _read_xlsx
    if content.startswith(b"\xd0\xcf\x11\xe0"):
        return _read_xls  # a locked .xlsx also starts like this, and fails to open
    return None


def _read_xlsx(content: bytes) -> Sheets:
    book = openpyxl.load_workbook(BytesIO(content), read_only=True, data_only=True)
    sheets = {}
    for sheet in book.worksheets:
        sheet.reset_dimensions()  # some programs save a wrong size, which would hide rows
        sheets[sheet.title] = list(sheet.iter_rows(values_only=True))
    return sheets


def _read_xls(content: bytes) -> Sheets:
    book = xlrd.open_workbook(file_contents=content)

    def value(cell: xlrd.sheet.Cell) -> object:
        if cell.ctype == xlrd.XL_CELL_DATE:
            return xlrd.xldate_as_datetime(cell.value, book.datemode)
        if cell.ctype == xlrd.XL_CELL_ERROR:
            return xlrd.error_text_from_code.get(cell.value, "#N/A")
        if cell.ctype == xlrd.XL_CELL_BOOLEAN:
            return bool(cell.value)
        return cell.value

    return {
        sheet.name: [[value(cell) for cell in sheet.row(r)] for r in range(sheet.nrows)]
        for sheet in book.sheets()
    }
