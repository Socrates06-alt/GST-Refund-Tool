import pytest
from openpyxl import Workbook

from app.core.file_kind import FileKind
from app.readers.errors import FileError
from app.readers.excel import open_sheets
from app.readers.kind import tell_kind
from tests.samples import workbooks as samples

MARCH = samples.march()


def kind(book):
    return tell_kind(open_sheets(samples.to_bytes(book)))


def test_a_2b_and_a_register():
    assert kind(samples.gstr_2b(MARCH.invoices)) is FileKind.TWO_B
    assert kind(samples.gstr_2b(period=None)) is FileKind.TWO_B
    assert kind(samples.register(MARCH.items)) is FileKind.REGISTER


def test_one_with_something_missing_is_still_told():
    book = samples.gstr_2b(MARCH.invoices)
    del book["B2B"]
    assert kind(book) is FileKind.TWO_B
    book = samples.register(MARCH.items)
    for row in book.active.iter_rows():
        for cell in row:
            if cell.value == "HSN Code":
                cell.value = "Code"
    assert kind(book) is FileKind.REGISTER


@pytest.mark.parametrize("book", [Workbook(), samples.master(MARCH.master_rows)])
def test_any_other_file(book):
    with pytest.raises(FileError, match="Not a 2B or a register"):
        kind(book)
