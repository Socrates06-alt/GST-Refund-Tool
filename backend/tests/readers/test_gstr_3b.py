import pytest

from app.core.dates import Month
from app.readers.errors import FileError
from app.readers.gstr_3b import read_gstr_3b
from tests.samples import workbooks
from tests.samples.gstr_3b import gstr_3b, lines_of, to_pdf

ROWS = {
    "sales": (100000, 12000.5, 1, 1, 0),
    "reverse_charge": (20000, 1000, 2, 2, 0),
    "reverse_charge_itc": (900, 2, 2, 0),
    "other_itc": (16800, 3, 3, -5.25),
    "by_rules": (10, 4, 4, 0),
    "others": (20, 5, 5, 0),
}


def refused(content):
    with pytest.raises(FileError) as error:
        read_gstr_3b(content)
    return error.value.finding.name


def test_a_filed_3b():
    found = read_gstr_3b(gstr_3b(**ROWS))
    assert (found.month, found.gstin) == (Month(2025, 3), workbooks.CLIENT)
    assert [list(row.values()) for row in found.rows.values()] == [
        [f"{amount:.2f}" for amount in row] for row in ROWS.values()
    ]
    assert list(found.rows["3.1(a)"]) == ["value", "igst", "cgst", "sgst", "cess"]
    assert list(found.rows["4(B)(2)"]) == ["igst", "cgst", "sgst", "cess"]


@pytest.mark.parametrize("month", [Month(2024, 12), Month(2025, 1), Month(2025, 4)])
def test_the_month_of_its_financial_year(month):
    assert read_gstr_3b(gstr_3b(month=month)).month == month


def test_the_older_wording_of_a_row():
    """Before August 2022, this row had only rules 42 and 43."""
    lines = [
        "(1) As per rules 42 & 43 of CGST Rules 1,234.00 - - 0.00" if "As per" in line else line
        for line in lines_of()
    ]
    row = read_gstr_3b(to_pdf(lines)).rows["4(B)(1)"]
    assert list(row.values()) == ["1234.00", "0.00", "0.00", "0.00"]


def test_files_that_cannot_be_used():
    assert refused(b"%PDF-1.4 damaged") == "Can't read the file"
    assert refused(to_pdf([])) == "Can't read the file"  # a scan has no text
    assert refused(to_pdf(["Form GSTR-1"])) == "Not a GSTR-3B"
    assert refused(gstr_3b(arn="")) == "Not filed yet"
    quarter = [line.replace("Period March", "Period Jan-Mar") for line in lines_of()]
    assert refused(to_pdf(quarter)) == "Not a monthly 3B"


@pytest.mark.parametrize("row", ["(d) Inward", "(3) Inward", "(5) All", "(1) As per", "(2) Others"])
def test_an_amount_is_never_guessed(row):
    lines = [line.rsplit(" ", 1)[0] if line.startswith(row) else line for line in lines_of()]
    assert refused(to_pdf(lines)) == "Can't read the file"
