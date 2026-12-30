from datetime import date
from decimal import Decimal as D
from random import Random

import pytest

from app.core.money import add_up, agree, tax_at, to_paisa
from app.core.source import Source
from app.inward.totals import Totals
from tests.inward.common import CREDIT, SUPPLIER, fill, invoice, item, master, rows


def short(filled):
    return [(row.hsn, row.rate, row.value, row.total_tax) for row in rows(filled)]


# --- Comparing the totals ---------------------------------------------------------------


def test_agrees_within_one_rupee():
    filled = fill(invoice(), item(value=50001))
    assert filled.totals is Totals.AGREE
    assert short(filled) == [("640620", 18, 50000, 9000)]


def test_2b_rate_replaces_different_rates():
    filled = fill(invoice(), item(value=20000, rate=5), item(value=30000, rate=12, hsn="6402"))
    assert filled.totals is Totals.RATE_FROM_2B
    assert short(filled) == [("640620", 18, 20000, 3600), ("6402", 18, 30000, 5400)]
    assert filled.old_rates == (5, 12)
    assert rows(filled)[0].sources["rate"] is Source.TWO_B


def test_2b_rate_replaces_one_wrong_rate():
    filled = fill(invoice(), item(value=20000, rate=5), item(value=30000, rate=5, hsn="6402"))
    assert {row.rate for row in rows(filled)} == {D(18)}
    assert filled.old_rates == (5,)


def test_only_the_tax_was_wrong():
    filled = fill(invoice(), item(tax=100))
    assert (filled.totals, filled.old_rates) == (Totals.RATE_FROM_2B, ())


def test_igst_in_2b_but_cgst_and_sgst_in_the_register():
    two_b = invoice(tax=0, igst=5000)
    filled = fill(two_b, item(value=30000, rate=5), item(value=20000, rate=17.5, hsn="6402"))
    assert filled.totals is Totals.AGREE
    assert [(row.rate, row.igst, row.cgst, row.sgst) for row in rows(filled)] == [
        (5, 1500, None, None),
        (D("17.5"), 3500, None, None),
    ]


def test_cgst_and_sgst_in_2b_but_igst_in_the_register():
    filled = fill(invoice(), item(value=20000, igst=True), item(value=30000, igst=True, hsn="6402"))
    assert [(row.igst, row.cgst, row.sgst) for row in rows(filled)] == [
        (None, 1800, 1800),
        (None, 2700, 2700),
    ]


PARTS = item(value=30000), item(value=20000, hsn="6402", rate=18)


@pytest.mark.parametrize("times", [2, 3, 4])
def test_a_bill_entered_again_is_used_once(times):
    one = fill(invoice(), *[item(item=f"Sole {n}") for n in range(times)])
    assert one.totals is Totals.REPEAT_REMOVED
    assert short(one) == [("640620", 18, 50000, 9000)]
    assert one.register_value == 50000 * times
    several = fill(invoice(), *(PARTS * times))
    assert several.totals is Totals.REPEAT_REMOVED
    assert short(several) == [("640620", 18, 30000, 5400), ("6402", 18, 20000, 3600)]


def test_real_lines_that_are_the_same_are_added():
    """2B's total tells them from a bill entered again."""
    half = item(value=25000)
    assert fill(invoice(), half, half).totals is Totals.AGREE
    twice = fill(invoice(), half, half, half, half)
    assert twice.totals is Totals.REPEAT_REMOVED
    for filled in (fill(invoice(), half, half), twice):
        assert short(filled) == [("640620", 18, 50000, 9000)]


def test_two_hsns_with_the_same_amount():
    """Both are on the bill, so both stay, even if the whole bill is entered again."""
    both = item(value=25000), item(value=25000, hsn="6402")
    for filled in (fill(invoice(), *both), fill(invoice(), *both, *both)):
        assert short(filled) == [("640620", 18, 25000, 4500), ("6402", 18, 25000, 4500)]


@pytest.mark.parametrize(
    ("items", "totals"),
    [
        ([item(), item(hsn="6402")], Totals.OTHER_HSN),
        ([item(), item(), item(hsn="6402")], Totals.OTHER_HSN),
        ([item(), item(hsn="BOX")], Totals.OTHER_HSN),
        ([item(hsn="BOX"), item(hsn="")], Totals.REPEAT_REMOVED),  # neither has an HSN
        ([item(value=100000)], Totals.MANY_TIMES),
        ([item(value=150000)], Totals.MANY_TIMES),
        ([item(value=45000), PARTS[1], item(value=15000), PARTS[1]], Totals.MANY_TIMES),
        ([item(value=20000), item(value=30000), item(hsn="6402")], Totals.MANY_TIMES),
        ([item(value=120000)], Totals.DIFFERENT),  # 2.4 times
        ([item(tax=9000), item(tax=9000), item(tax=0)], Totals.DIFFERENT),  # the tax only twice
        ([item(value=100002)], Totals.DIFFERENT),
        ([item(value=100001, tax=18000)], Totals.MANY_TIMES),  # within ₹1
    ],
)
def test_some_times_2b(items, totals):
    assert fill(invoice(), *items).totals is totals


def test_use_2b():
    thirds = fill(invoice(), item(value=90000), item(value=60000, hsn="6402"), use_2b=True)
    assert short(thirds) == [("640620", 18, 30000, 5400), ("6402", 18, 20000, 3600)]
    items = item(value=40000), item(value=60000, hsn="6402")
    asked = fill(invoice(), *items)
    assert asked.totals is Totals.MANY_TIMES
    assert [row.value for row in rows(asked)] == [40000, 60000]
    answered = fill(invoice(), *items, use_2b=True)
    assert short(answered) == [("640620", 18, 20000, 3600), ("6402", 18, 30000, 5400)]


def test_does_not_add_up():
    one = fill(invoice(), item(value=30000))
    assert one.totals is Totals.DIFFERENT
    assert short(one) == [("640620", 18, 50000, 9000)]  # one row has 2B's amounts
    several = fill(invoice(), item(value=30000), item(value=9, hsn="6402"))
    assert [row.value for row in rows(several)] == [30000, 9]
    # 2B's tax isn't at any one rate, so it can't replace the register's rates
    mixed = fill(invoice(tax=4000), item(value=20000, rate=5), item(value=30000, rate=12))
    assert mixed.totals is Totals.DIFFERENT


# --- HSN, rate and category -------------------------------------------------------------


@pytest.mark.parametrize("hsn", ["BOX", "64", ""])
def test_a_bad_hsn_is_taken_from_the_master_if_it_has_only_one(hsn):
    [row] = rows(fill(invoice(), item(hsn=hsn)))
    assert (row.hsn, row.sources["hsn"]) == ("640620", Source.MASTER)
    several = master(("640620", "Inputs"), ("6402", "Inputs"))
    assert several.hsns(SUPPLIER) == ["6402", "640620"]
    assert rows(fill(invoice(), item(hsn=hsn), using=several))[0].hsn == ""


def test_not_in_the_register():
    filled = fill(invoice())
    [row] = rows(filled)
    assert filled.match is None
    assert (row.hsn, row.rate, row.category) == ("640620", 18, "Inputs")
    assert (row.sources["hsn"], row.sources["rate"]) == (Source.MASTER, Source.CALCULATED)
    [row] = rows(fill(invoice(tax=4030), using=master()))
    assert (row.hsn, row.rate, row.category) == ("", D("8.06"), "")


def test_a_removed_match():
    assert fill(invoice(), item(), match_removed=True).match is None


def test_cgst_and_sgst_rates_that_differ_leave_the_rate_blank():
    odd = item(cgst_rate=D(9), sgst_rate=D(6))
    assert rows(fill(invoice(), odd))[0].rate is None
    # unless 2B's rate is used
    assert rows(fill(invoice(), item(tax=100, sgst_rate=D(6))))[0].rate == 18


def test_a_register_without_rates():
    no_rate = {"igst_rate": None, "cgst_rate": None, "sgst_rate": None}
    assert rows(fill(invoice(), item(**no_rate)))[0].rate == 18
    two = item(value=20000, tax=1000, **no_rate), item(value=30000, tax=3600, hsn="6402", **no_rate)
    assert [row.rate for row in rows(fill(invoice(tax=4600), *two))] == [5, 12]


@pytest.mark.parametrize(
    ("hsn", "group", "category"),
    [
        ("996511", "", "Input Services"),
        ("640620", "RAW MATERIALS", "Inputs"),
        ("640620", "Fixed Asset", ""),
        ("848049", "Fixed Asset", "Capital Goods"),
        ("6402", "", ""),
    ],
)
def test_category(hsn, group, category):
    using = master(("640620", "Inputs"), ("848049", "Capital Goods"))
    [row] = rows(fill(invoice(), item(hsn=hsn, group=group), using=using))
    assert row.category == category


# --- Making the rows --------------------------------------------------------------------


def test_items_that_are_alike_become_one_row():
    items = item(value=20000), item(value=30000, item="TPR SOLE")
    [row] = rows(fill(invoice(), *items))
    assert (row.value, row.items) == (50000, ("PU SOLE", "TPR SOLE"))


def test_the_same_hsn_with_two_categories_stays_two_rows():
    items = item(value=20000), item(value=30000, group="Fixed Asset")
    assert [row.category for row in rows(fill(invoice(), *items))] == ["Inputs", ""]


def test_items_without_an_hsn_join_only_if_they_are_the_same_item():
    items = [
        item(value=v, item=name, hsn="") for v, name in ((10000, "A"), (15000, "A"), (25000, "B"))
    ]
    found = rows(fill(invoice(), *items, using=master()))
    assert [(row.items, row.value) for row in found] == [(("A",), 25000), (("B",), 25000)]


def test_the_difference_goes_to_the_first_of_the_largest():
    items = (
        item(value=25000),
        item(value=D("25000.40"), hsn="6402"),
        item(value=D("0.30"), hsn="6403"),
    )
    found = rows(fill(invoice(), *items))
    assert [row.value for row in found] == [25000, D("24999.70"), D("0.30")]
    items = item(value=25000), item(value=25000, hsn="6402")
    found = rows(fill(invoice(value=50001), *items))
    assert [row.value for row in found] == [25001, 25000]


def test_cess():
    [row] = rows(fill(invoice(cess=600), item()))
    assert (row.cess, row.total_tax) == (600, 9600)
    split = rows(fill(invoice(cess=600), item(value=20000), item(value=30000, hsn="6402")))
    assert [row.cess for row in split] == [None, None]


def test_a_note_entered_with_minus_signs():
    items = item(value=-400), item(value=-600, hsn="6402")
    filled = fill(invoice(value=1000, tax=180, type=CREDIT), *items)
    assert short(filled) == [("640620", 18, 400, 72), ("6402", 18, 600, 108)]


def test_split_rows_always_equal_2b_and_fit_their_rate():
    """Many made-up invoices, with 2B rounded once and the register rounded for each item."""
    random = Random(1)
    for _ in range(500):
        rates = random.choices([5, 12, 18, 28], k=random.randint(2, 6))
        items, tax = [], D(0)
        for place, rate in enumerate(rates):
            value = D(random.randint(100, 9_999_999)) / 100
            half = to_paisa(tax_at(value, D(rate)) / 2)
            items.append(item(value=value, rate=rate, tax=2 * half, hsn=f"64{place:02d}"))
            tax += tax_at(value, D(rate)) / 2
        half = to_paisa(tax)
        two_b = invoice(value=add_up(*(one.value for one in items)), cgst=half, sgst=half)
        filled = fill(two_b, *items)
        found = rows(filled)
        assert filled.totals is Totals.AGREE
        assert add_up(*(row.value for row in found)) == two_b.amounts.value
        assert add_up(*(row.cgst for row in found)) == half
        assert add_up(*(row.sgst for row in found)) == half
        assert all(agree(tax_at(row.value, row.rate), row.total_tax) for row in found)


def test_rates_follow_the_date():
    after = date(2025, 9, 22)
    assert rows(fill(invoice(tax=6000)))[0].rate == 12
    assert rows(fill(invoice(tax=20000, date=after)))[0].rate == 40
