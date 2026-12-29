import pytest

from app.readers.master import MasterRow
from app.setup.master import check_master, remove_repeats
from tests.samples.workbooks import CLIENT, KESTREL, NORTHGATE

NAME, GSTIN = NORTHGATE
GOOD = MasterRow(GSTIN, NAME, "640620", "Inputs")


def names(*rows):
    return [[finding.name for finding in found] for found in check_master(rows, CLIENT)]


def test_a_good_row():
    assert names(GOOD) == [[]]


@pytest.mark.parametrize(
    ("gstin", "hsn", "category", "expected"),
    [
        ("", "6406", "Inputs", {"GSTIN missing": "Type the supplier's GSTIN"}),
        ("32AAAA", "6406", "Inputs", {"GSTIN invalid": "Correct it from the bill"}),
        (CLIENT, "6406", "Inputs", {"Client's own GSTIN": "Type the supplier's GSTIN instead"}),
        (GSTIN, "", "Inputs", {"HSN missing": "Type 4, 6 or 8 digits"}),
        (GSTIN, "64", "Inputs", {"HSN invalid": "Type 4, 6 or 8 digits"}),
        (GSTIN, "6406", "", {"Category missing": "Pick Inputs or Capital Goods"}),
        (GSTIN, "6406", "Raw", {"Category missing": "Pick Inputs or Capital Goods"}),
        (GSTIN, "9965", "", {"Category missing": "Pick Input Services"}),
        (GSTIN, "9965", "Inputs", {"Wrong category": "Pick Input Services for a service"}),
        (GSTIN, "6406", "Input Services",
         {"Wrong category": "Pick Inputs or Capital Goods for goods"}),
        ("", "64", "", {
            "GSTIN missing": "Type the supplier's GSTIN", "HSN invalid": "Type 4, 6 or 8 digits",
        }),
        ("", "6406", "", {
            "GSTIN missing": "Type the supplier's GSTIN",
            "Category missing": "Pick Inputs or Capital Goods",
        }),
    ],
)  # fmt: skip
def test_errors(gstin, hsn, category, expected):
    [found] = check_master([MasterRow(gstin, NAME, hsn, category)], CLIENT)
    assert {finding.name: finding.line for finding in found} == expected


def test_one_bad_row_does_not_stop_the_others():
    assert names(GOOD, MasterRow(GSTIN, NAME, "BOX", "Inputs")) == [[], ["HSN invalid"]]


def test_two_categories_is_an_error_on_both():
    other = MasterRow(GSTIN, NAME, "640620", "Capital Goods")
    elsewhere = MasterRow(KESTREL[1], KESTREL[0], "640620", "Capital Goods")
    assert names(GOOD, other, elsewhere) == [["Two categories"], ["Two categories"], []]


def test_an_exact_repeat_is_kept_once():
    other = MasterRow(GSTIN, NAME, "6402", "Inputs")
    assert remove_repeats([GOOD, other, GOOD]) == [GOOD, other]
