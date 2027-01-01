"""Steps 3 to 8: GSTR-1 is the base, and the register gives only the HSN."""

from dataclasses import replace
from datetime import date
from decimal import Decimal as D

import pytest

from app.core.dates import Month
from app.core.source import Source
from app.outward.b2c_small import small_parts
from app.outward.fill import fill_all
from app.outward.from_gstr1 import Sale as Filled
from app.outward.from_gstr1 import SupplyType, fill_details
from app.outward.hsn import Hsns
from app.outward.matching import MatchKind
from app.outward.totals import Totals
from app.readers.excel import open_sheets
from app.readers.gstr1 import read_gstr_1
from app.readers.register import SALES_HEADINGS, read_register
from tests.samples import sales as samples
from tests.samples import workbooks
from tests.samples.sales import ASTER, BIRCH, CASH, CEDAR, CREDIT, GLUE, SANDAL_A, SANDAL_B, Sale

MARCH = Month(2025, 3)
CASE = replace(SANDAL_A, name="CASE", hsn="4202", amount=3000, rate=18, group="BAGS")


def read(sales, totals=()):
    return read_gstr_1(samples.to_json(samples.gstr_1(sales, totals)))


def lines_of(sales, change=None):
    """The register's lines, as they're read from a file."""
    book = samples.sales_register(sales)
    items = read_register(open_sheets(workbooks.to_bytes(book)), SALES_HEADINGS).items
    return [replace(item, **change) for item in items] if change else list(items)


def fill(sales, lines=None, totals=(), *, hsns=None, leave=(), change=None):
    made = read(sales, totals)
    of_register = lines_of(sales if lines is None else lines, change) if lines != () else []
    documents = [Filled.of(one, one.lines) for one in made.documents]
    return fill_all(documents, small_parts(made.small), of_register, hsns or Hsns(), [MARCH], leave)


def shown(rows):
    """HSN, rate, value, IGST, CGST, SGST and cess."""
    return [(r.hsn, r.rate, r.value, r.igst, r.cgst, r.sgst, r.cess) for r in rows]


def test_a_month_where_everything_agrees():
    filled = fill(samples.march())
    assert [one.match for one in filled.sales] == [MatchKind.EXACT] * 3
    assert [one.totals for one in filled.sales] == [Totals.AGREE] * 3
    first, second, third = (shown(one.rows) for one in filled.sales)
    # Two sandals with one HSN are one row. Two items at 18% keep their own
    assert first == [
        ("640299", 12, 3000, None, 180, 180, None),
        ("35069190", 18, 500, None, 45, 45, None),
        ("39201011", 18, 1000, None, 90, 90, None),
    ]
    assert second == [("640299", 12, 5000, 600, None, None, None)]
    assert third == [("640299", 12, 2000, None, 120, 120, None)]
    assert filled.unused == ()


def test_details():
    [document] = read([Sale(CEDAR, "SF/1", "05-03-2025", (SANDAL_A,), igst=True)]).documents
    details = fill_details(document)
    assert (details.supply_type, details.number, details.date) == ("B2B", "SF/1", date(2025, 3, 5))
    large = Sale(CASH, "SF/2", "05-03-2025", (SANDAL_A,), igst=True, place="29")
    [document] = read([large]).documents
    assert fill_details(document).supply_type == SupplyType.B2C_LARGE


# --- Matching -----------------------------------------------------------------------------


def one(number="SF/007", buyer=ASTER, lines=(SANDAL_A,), **more):
    return Sale(buyer, number, "04-03-2025", lines, **more)


@pytest.mark.parametrize(
    ("in_register", "kind"),
    [
        (one(), MatchKind.EXACT),
        (one(buyer=BIRCH), MatchKind.EXACT),  # the number is enough, as it's the client's own
        (one("SF-7"), MatchKind.CLOSE),
        (one("SF-7", buyer=BIRCH), None),
        (one("SF-7", lines=(SANDAL_B,)), None),
        (one("SF/8"), None),
    ],
)
def test_matching(in_register, kind):
    filled = fill([one()], [in_register])
    assert filled.sales[0].match is kind
    assert len(filled.unused) == (kind is None)


def test_two_that_could_be_the_same_arent_matched():
    filled = fill([one()], [one("SF-7"), one("SF 7")])
    assert filled.sales[0].match is None


def test_an_exact_match_comes_first():
    filled = fill([one("SF-7"), one("SF/007")], [one("SF-7")])
    assert [each.match for each in filled.sales] == [MatchKind.EXACT, None]


def test_notes_and_removed_matches_arent_matched():
    note = one("SF/9", kind=CREDIT)
    filled = fill([one(), note], [one(), one("SF/9")], leave={0})
    assert [each.match for each in filled.sales] == [None, None]
    assert shown(filled.sales[1].rows) == [("", 12, 1000, None, 60, 60, None)]
    assert filled.sales[1].name == "Aster Footwear"  # from the register, though it isn't matched


# --- Amounts ------------------------------------------------------------------------------


def test_a_repeat_is_removed():
    sale = one(lines=(SANDAL_A, GLUE))
    [filled] = fill([sale], [sale, sale]).sales
    assert filled.totals is Totals.REPEAT_REMOVED
    assert [row.value for row in filled.rows] == [1000, 500]


def test_an_item_twice_on_a_bill_stays():
    [filled] = fill([one(lines=(SANDAL_A, SANDAL_A))]).sales
    assert (filled.totals, filled.rows[0].value) == (Totals.AGREE, 2000)


def test_the_one_rate_of_gstr1_is_used():
    at_5 = one(lines=(replace(SANDAL_A, rate=5),))
    [filled] = fill([at_5], [one(lines=(replace(SANDAL_A, rate=18),))]).sales
    assert shown(filled.rows) == [("640299", 5, 1000, None, 25, 25, None)]
    assert filled.old_rates == (18,)


def test_the_head_of_gstr1_is_used():
    [filled] = fill([one(igst=True)], [one()]).sales
    assert shown(filled.rows) == [("640299", 12, 1000, 120, None, None, None)]


def test_a_different_value():
    """The register's amounts stay, so the client sees which row is wrong."""
    [filled] = fill([one(lines=(SANDAL_A, GLUE))], [one(lines=(SANDAL_A, CASE))]).sales
    assert filled.totals is Totals.DIFFERENT
    assert shown(filled.rows) == [
        ("640299", 12, 1000, None, 60, 60, None),
        ("4202", 18, 3000, None, 270, 270, None),
    ]


def test_a_line_that_fits_no_rate():
    whole = one(lines=(replace(SANDAL_A, amount=10000), replace(CASE, amount=5000)))
    register = one(lines=(replace(CASE, amount=15000),))
    [filled] = fill([whole], [register]).sales
    assert shown(filled.rows) == [("4202", None, 15000, None, None, None, None)]


def test_what_is_at_0_is_left_out():
    free = replace(SANDAL_A, name="BOOK", hsn="4901", amount=700, rate=0)
    with_free = one(lines=(SANDAL_A, free))
    for register in (with_free, one()):  # the register may or may not have it
        [filled] = fill([with_free], [register]).sales
        if register is with_free:
            assert filled.totals is Totals.AGREE
        assert shown(filled.rows) == [("640299", 12, 1000, None, 60, 60, None)]
    [filled] = fill([one()], [with_free]).sales  # and GSTR-1 may not
    assert (filled.totals, len(filled.rows)) == (Totals.AGREE, 1)


def test_rates_worked_out_from_the_tax():
    none = dict.fromkeys(("igst_rate", "cgst_rate", "sgst_rate"))
    filled = fill(samples.march(), change=none)
    assert [each.totals for each in filled.sales] == [Totals.AGREE] * 3
    assert [row.rate for row in filled.sales[0].rows] == [12, 18, 18]


def test_up_to_a_rupee_goes_to_the_largest_row():
    lines = (replace(GLUE, amount=100.3), replace(CASE, amount=200.3))
    [document] = read([one(lines=(replace(CASE, amount=301),))]).documents
    sale = Filled.of(document, document.lines)
    filled = fill_all([sale], [], lines_of([one(lines=lines)]), Hsns(), [MARCH])
    rows = filled.sales[0].rows
    assert [row.value for row in rows] == [D("100.30"), D("200.70")]
    assert sum(row.cgst for row in rows) == sale.amounts.cgst


def test_cess():
    """The register doesn't have it, so only a rate with one row can be filled."""
    [filled] = fill([one(cess=40)]).sales
    assert filled.rows[0].cess == 40
    [filled] = fill([one(lines=(GLUE, CASE), cess=40)]).sales
    assert [row.cess for row in filled.rows] == [None, None]


# --- HSN ----------------------------------------------------------------------------------


NAMELESS = replace(SANDAL_A, hsn="")


def test_where_the_hsn_comes_from():
    sale = one(lines=(NAMELESS,))
    assert fill([sale]).sales[0].rows[0].hsn == ""
    saved = Hsns({"sandal a": "640220"}, [("SANDAL A", "640299")])
    [row] = fill([sale], hsns=saved).sales[0].rows
    assert (row.hsn, row.sources["hsn"]) == ("640220", Source.SAVED_ANSWER)
    [row] = fill([sale], hsns=Hsns({}, [(" Sandal  a", "640299")])).sales[0].rows
    assert (row.hsn, row.sources["hsn"]) == ("640299", Source.REGISTER)
    [row] = (
        fill([sale], hsns=Hsns({}, [("SANDAL A", "640299"), ("SANDAL A", "4202")])).sales[0].rows
    )
    assert (row.hsn, row.hsn_options) == ("", ("4202", "640299"))


def test_items_without_an_hsn_arent_joined():
    other = replace(NAMELESS, name="SANDAL C", group="Primary")
    [filled] = fill([one(lines=(NAMELESS, other, NAMELESS))]).sales
    assert [(r.items, r.value, r.groups) for r in filled.rows] == [
        (("SANDAL A",), 2000, ("GENTS",)),
        (("SANDAL C",), 1000, ()),
    ]


# --- B2C-Small ----------------------------------------------------------------------------


def walk_in(number, *lines, on="07-03-2025", igst=False):
    return Sale(CASH, number, on, lines, igst=igst)


def test_b2c_small_is_one_row_for_each_hsn_and_rate():
    bills = [walk_in("C/1", SANDAL_A, GLUE), walk_in("C/2", SANDAL_B, igst=True)]
    totals = [samples.small(1000, 12), samples.small(2000, 12, igst=True), samples.small(500, 18)]
    filled = fill([], bills, totals)
    assert shown(filled.small) == [
        ("640299", 12, 3000, 240, 60, 60, None),
        ("35069190", 18, 500, None, 45, 45, None),
    ]
    assert filled.unused == ()


def test_b2c_small_split_between_items():
    bag = replace(SANDAL_A, name="BAG", hsn="4202", amount=500)
    filled = fill([], [walk_in("C/1", SANDAL_A), walk_in("C/2", bag, igst=True)],
                  [samples.small(1000.6, 12), samples.small(500, 12, igst=True)])  # fmt: skip
    assert shown(filled.small) == [
        ("640299", 12, D("1000.60"), None, D("60.04"), D("60.04"), None),
        ("4202", 12, 500, 60, None, None, None),
    ]


def test_b2c_small_with_returns():
    """Credit notes are in GSTR-1's total but not in the register, so it has more."""
    [row] = fill([], [walk_in("C/1", SANDAL_A)], [samples.small(800, 12)]).small
    assert shown([row]) == [("640299", 12, 1000, None, 60, 60, None)]


def test_only_what_gstr1_has_is_filled():
    bills = [walk_in("C/1", GLUE), walk_in("C/2", SANDAL_A, on="07-02-2025")]
    filled = fill([], bills, [samples.small(-200, 12)])
    assert shown(filled.small) == [("", 12, -200, None, -12, -12, None)]
    assert [entry.number for entry in filled.unused] == ["C/1", "C/2"]
    assert fill([], bills).small == ()
