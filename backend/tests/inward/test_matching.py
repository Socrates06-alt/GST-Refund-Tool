from dataclasses import replace
from datetime import date
from itertools import permutations

from app.inward.matching import dates_not_covered, match_all
from tests.inward.common import CREDIT, DAY, DEBIT, OTHER, entries, invoice, item

NEXT_YEAR = date(2025, 4, 4)


def match(invoices, *items):
    """The kind of match and the register's number, for each invoice."""
    found = match_all(invoices, entries(*items)).found
    return [
        (found[i].kind.value, found[i].entry.number) if i in found else None
        for i in range(len(invoices))
    ]


def test_exact_even_if_the_amounts_differ():
    assert match([invoice()], item(value=70)) == [("Exact", "A/1")]


def test_loose_only_if_the_amounts_agree():
    assert match([invoice("SF/007/24-25")], item("sf-7-24 25")) == [("Loose", "sf-7-24 25")]
    assert match([invoice("SF/007")], item("SF7", value=70)) == [None]


def test_close_needs_the_same_date_and_amounts():
    assert match([invoice("A/1")], item("B/9")) == [("Close", "B/9")]
    assert match([invoice("A/1")], item("B/9", value=50002)) == [None]
    assert match([invoice("A/1")], item("B/9", date=date(2025, 3, 5))) == [None]


def test_two_possible_matches_are_no_match():
    assert match([invoice("A/1")], item("B/8"), item("B/9")) == [None]
    assert match([invoice("A/1"), invoice("A/2")], item("B/9")) == [None, None]
    # The same for two that are both loose
    assert match([invoice("SF/7")], item("SF-7"), item("SF 7")) == [None]


def test_a_weaker_match_never_takes_an_exact_one():
    found = match([invoice("A-1"), invoice("A/1")], item("A/1"))
    assert found == [None, ("Exact", "A/1")]


def test_another_or_a_blank_gstin_is_no_match():
    assert match([invoice()], item(gstin=OTHER)) == [None]
    assert match([invoice()], item(gstin="")) == [None]


def test_the_right_financial_year():
    this, following = invoice(), invoice(date=NEXT_YEAR)
    both = item(value=1), item(value=2, date=NEXT_YEAR)
    found = match_all([following, this], entries(*both)).found
    assert [found[place].amounts.value for place in (0, 1)] == [2, 1]


def test_a_note_needs_its_amounts_to_agree():
    note = invoice(value=1000, tax=180, type=CREDIT)
    assert match([note], item()) == [None]
    assert match([note], item(value=1000)) == [("Exact", "A/1")]
    assert match([note], item(value=-1000)) == [("Exact", "A/1")]
    assert match([invoice(value=1000, tax=180, type=DEBIT)], item(value=-1000)) == [
        ("Exact", "A/1")
    ]


def test_an_invoice_comes_before_a_note_with_the_same_number():
    assert match([invoice(type=CREDIT), invoice()], item()) == [None, ("Exact", "A/1")]


def test_an_entry_is_used_once_and_the_rest_are_kept():
    result = match_all([invoice(), invoice()], entries(item(), item("Z/9", gstin=OTHER)))
    assert list(result.found) == [0]
    assert [entry.number for entry in result.unused] == ["Z/9"]


def test_a_removed_match_frees_its_entry():
    result = match_all([invoice()], entries(item()), leave={0})
    assert result.found == {}
    assert len(result.unused) == 1


def test_the_order_of_the_registers_does_not_matter():
    invoices = [invoice("A/1"), invoice("A/2", 100, 18), invoice("C/3", 200, 36)]
    items = [item("A/1"), item("A-2", 100), item("X", 200)]
    expected = [("Exact", "A/1"), ("Loose", "A-2"), ("Close", "X")]
    for order in permutations(items):
        assert match(invoices, *order) == expected


def test_dates_not_covered():
    early, late = date(2025, 2, 1), date(2025, 3, 31)
    invoices = [invoice(date=on) for on in (late, early, DAY, DAY)]
    register = [item(), replace(item(), date=date(2025, 3, 10))]
    assert dates_not_covered(invoices, [register]) == [early, late]
    assert dates_not_covered(invoices, []) == [early, DAY, late]
