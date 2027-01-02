"""What follows from each change in one invoice, without saving."""

from decimal import Decimal as D

import pytest

from app.core.source import Source
from app.inward.review import edit
from app.inward.review.bill import confirm_bill
from app.inward.review.edit import Lookups
from app.inward.review.store import TABLES
from app.lists.blocked_credit import BlockedAnswer
from app.review.marks import Choice, Option
from app.review.sheet import from_saved, to_saved
from tests.inward.common import (
    CREDIT,
    OTHER,
    SOLES,
    SUPPLIER,
    errors,
    invoice,
    item,
    marks,
    master,
    sheet,
    type_amounts,
)

LOOKUPS = Lookups(SOLES, {})
BOTH = master(("640620", "Inputs"), ("6402", "Capital Goods"), ("640620", "Capital Goods", OTHER))


def change(made, name, typed, row=0, using=SOLES, answers=None):
    return edit.change_cell(made, made.rows[row], name, typed, Lookups(using, answers or {}))


def amounts(made):
    return [(row.value, row.igst, row.cgst, row.sgst, row.total_tax) for row in made.rows]


def test_a_mixed_invoice_is_split():
    """10,000 with tax 1,500 is really 5,000 at 12% and 5,000 at 18%."""
    made = sheet(invoice(value=10000, tax=1500))
    assert errors(made) == ["Unusual rate 15%"]
    edit.add_row(made, made.rows[0])
    for row, rate in enumerate((12, 18)):
        change(made, "hsn", "640620", row)
        change(made, "rate", f"{rate}%", row)
        change(made, "value", "4,800" if row else "5,000", row)
    [found] = [m for m in marks(made)[0].errors if m.name == "Doesn't add up to 2B"]
    assert found.why.endswith("So the value is 200.00 less and the tax is 36.00 less.")
    change(made, "value", 5000, 1)
    assert amounts(made) == [(5000, None, 300, 300, 600), (5000, None, 450, 450, 900)]
    assert [row.eligible_itc for row in made.rows] == [600, 900]
    assert errors(made) == errors(made, row=1) == []


def test_taxes_follow_2b_heads():
    made = sheet(invoice(value=10000, tax=0, igst=1500))
    edit.add_row(made, made.rows[0])
    change(made, "value", 5000, 1)
    change(made, "rate", 18, 1)
    assert amounts(made)[1] == (5000, 900, None, None, 900)


def test_one_row_keeps_2b_taxes():
    made = sheet(invoice())
    change(made, "rate", 12)
    assert made.rows[0].total_tax == 9000
    assert errors(made) == ["Tax doesn't match rate"]


def test_total_and_eligible_itc_follow_a_tax():
    made = sheet(invoice())
    change(made, "cgst", "4,501")
    row = made.rows[0]
    assert (row.total_tax, row.eligible_itc) == (9001, 9001)
    # A typed total stays, until it's cleared
    change(made, "total_tax", 5)
    change(made, "cgst", 4500)
    assert row.total_tax == 5
    change(made, "total_tax", "")
    assert (row.total_tax, row.sources["total_tax"]) == (9000, Source.CALCULATED)


def test_17_5_leads_to_eligibility():
    made = sheet(invoice())
    row = made.rows[0]
    for answer, eligible, itc in (
        ("Yes", "No", 0),
        ("Partially", "Partially", None),
        ("No", "Yes", 9000),
    ):
        change(made, "blocked", answer)
        assert (row.eligible, row.eligible_itc) == (eligible, itc)
    # Typed again after the 17(5) answer changes
    change(made, "eligible", "No")
    assert (row.eligible, row.eligible_itc) == ("No", 0)
    change(made, "blocked", "Yes")
    assert not row.is_typed("eligible")


def test_a_split_note_asks_for_each_share():
    made = sheet(invoice(value=10000, tax=1800, type=CREDIT, declared_reduction=D(1000)))
    assert made.rows[0].eligible_itc == 1000
    edit.add_row(made, made.rows[0])
    assert made.rows[0].eligible_itc is None


def test_a_changed_hsn_finds_its_category_and_17_5():
    made = sheet(invoice(), using=BOTH)
    row = made.rows[0]
    change(made, "hsn", "6402", using=BOTH)
    assert (row.category, row.sources["category"], row.blocked) == ("Capital Goods", "Master", "No")
    change(made, "hsn", "996511", using=BOTH)
    assert row.category == "Input Services"
    change(made, "hsn", "8703", using=BOTH)
    assert (row.category, row.blocked, row.eligible) == ("", "", "")
    change(made, "hsn", "8703 ", using=BOTH, answers={"8703": BlockedAnswer.YES})
    change(made, "hsn", "87", using=BOTH)
    change(made, "hsn", "8703", using=BOTH, answers={"8703": BlockedAnswer.YES})
    assert (row.blocked, row.sources["blocked"], row.eligible) == ("Yes", "Saved answer", "No")


def test_typed_cells_stay_when_the_hsn_changes():
    made = sheet(invoice())
    change(made, "category", "Capital Goods")
    change(made, "blocked", "Yes")
    change(made, "hsn", "6402", using=BOTH)
    assert (made.rows[0].category, made.rows[0].blocked) == ("Capital Goods", "Yes")


def test_details_are_for_the_whole_invoice():
    made = sheet(invoice(), item(value=20000), item(value=30000, hsn="6402"), using=BOTH)
    change(made, "gstin", OTHER.lower(), row=1, using=BOTH)
    assert made.gstin == OTHER
    assert [row.category for row in made.rows] == ["Capital Goods", ""]
    edit.put_back_details(made, Lookups(BOTH, {}))
    assert made.gstin == SUPPLIER
    assert [row.category for row in made.rows] == ["Inputs", "Capital Goods"]
    assert marks(made, using=BOTH)[0].notes == []


@pytest.mark.parametrize(
    ("name", "typed", "error"),
    [
        ("value", "abc", "Taxable Value invalid"),
        ("rate", "18 or 12", "Tax Rate invalid"),
        ("date", "31-02-2025", "Date invalid"),
        ("cess", "1E99", "Cess invalid"),
        ("igst", "9,000", "IGST with CGST or SGST"),
    ],
)
def test_what_cannot_be_read_is_an_error(name, typed, error):
    made = sheet(invoice())
    change(made, name, typed)
    assert error in errors(made)
    target = made if name == "date" else made.rows[0]
    assert target.unreadable.get(name, "") == ("" if name == "igst" else typed)
    good = {"value": 50000, "rate": 18, "date": "04/03/2025", "cess": "", "igst": 0}
    change(made, name, good[name])
    assert errors(made) == []


def test_only_the_dropdown_values_are_taken():
    with pytest.raises(ValueError, match="not in the dropdown"):
        change(sheet(invoice()), "category", "Raw material")


def test_typing_the_same_is_no_change():
    made = sheet(invoice())
    assert not change(made, "value", "50,000.00")
    assert not change(made, "number", "A/1")
    # but typing an unusual rate again accepts it
    unusual = sheet(invoice(tax=7375))
    assert change(unusual, "rate", "14.75")
    assert errors(unusual) == []


def test_rows_that_become_the_same_are_joined():
    made = sheet(invoice(), item(value=20000), item(value=30000, hsn="6402"), using=BOTH)
    change(made, "category", "Inputs", 1)
    change(made, "hsn", "640620", 1)
    assert amounts(made) == [(50000, None, 4500, 4500, 9000)]
    assert errors(made) == []


def test_joining_keeps_what_was_typed():
    made = sheet(invoice(), item(value=20000), item(value=30000, hsn="6402"), using=BOTH)
    change(made, "blocked", "Yes", 1)
    change(made, "category", "Inputs", 1)
    change(made, "hsn", "640620", 1)
    [row] = made.rows
    assert (row.blocked, row.eligible, row.eligible_itc) == ("Partially", "Partially", 3600)
    assert errors(made) == []


def test_a_row_without_a_value_is_not_joined_yet():
    made = sheet(invoice())
    edit.add_row(made, made.rows[0])
    change(made, "hsn", "640620", 1)
    change(made, "rate", 18, 1)
    assert len(made.rows) == 2


def test_use_2b_amounts():
    made = sheet(invoice(cess=600))
    for name, typed in (("value", 1), ("cgst", "x"), ("sgst", ""), ("cess", 5), ("total_tax", 7)):
        change(made, name, typed)
    edit.use_2b_amounts(made)
    assert amounts(made) == [(50000, None, 4500, 4500, 9600)]
    assert made.rows[0].cess == 600
    assert errors(made) == []


def test_register_different_but_2b_is_right():
    made = sheet(invoice(), item(value=30000))
    assert errors(made) == ["Doesn't add up to 2B"]
    edit.use_2b_amounts(made)
    assert errors(made) == []


BILL = Choice.USE_BILL


def confirmed(two_b=None, value=45000, half=4050):
    made = sheet(two_b or invoice())
    type_amounts(made, value, half)
    assert BILL in marks(made)[0].errors[0].choices
    confirm_bill(made)
    return made


def test_2b_is_wrong_and_the_bill_has_less():
    made = confirmed()
    assert errors(made) == []
    [note] = marks(made)[0].notes
    assert note.name == "Bill's amounts used"
    assert "1A has a value of 45,000.00 and tax of 8,100.00. 2B has a value of 50,0" in note.why
    assert note.choices == (Choice.USE_2B,)
    assert made.rows[0].eligible_itc == 8100
    edit.use_2b_amounts(made)
    assert errors(made) == marks(made)[0].notes == []
    type_amounts(made, 45000, 4050)
    assert errors(made) == ["Doesn't add up to 2B"]  # asked again


def test_it_is_asked_again_if_1a_or_2b_changes():
    made = confirmed()
    type_amounts(made, 40000, 3600)
    assert errors(made) == ["Doesn't add up to 2B"]
    made = confirmed()
    other = invoice(value=48000, tax=8640)
    made.document = other.document, other.month
    assert errors(made) == ["Doesn't add up to 2B"]


def test_more_than_2b_cannot_be_confirmed():
    made = sheet(invoice())
    type_amounts(made, 55000, 4950)
    [mark] = marks(made)[0].errors
    assert (mark.name, mark.choices) == ("More than 2B", (Choice.USE_2B,))
    confirm_bill(made)  # even if it was
    assert errors(made) == ["More than 2B"]


def test_less_value_but_more_tax_is_more():
    made = sheet(invoice())
    type_amounts(made, 45000, 5000)
    [mark] = [m for m in marks(made)[0].errors if m.field == "value"]
    assert mark.name == "More than 2B"
    assert "the value is 5,000.00 less and the tax is 1,000.00 more" in mark.why
    assert BILL not in mark.choices


def test_a_credit_note_is_the_other_way_round():
    two_b = invoice(value=10000, tax=1800, type=CREDIT)
    made = confirmed(two_b, 12000, 1080)
    assert errors(made) == []
    assert [note.name for note in marks(made)[0].notes] == ["Bill's amounts used"]
    made = sheet(two_b)
    type_amounts(made, 8000, 720)
    [mark] = marks(made)[0].errors
    assert (mark.name, mark.choices) == ("Less than 2B", (Choice.USE_2B,))


def test_another_head_cannot_be_confirmed():
    made = sheet(invoice(tax=0, igst=9000))
    change(made, "igst", "")
    type_amounts(made, 45000, 4050)
    [mark] = marks(made)[0].errors
    assert (mark.name, mark.choices) == ("Doesn't add up to 2B", (Choice.USE_2B,))
    assert mark.why.endswith("the tax is 900.00 less. 2B has the tax as IGST.")


def test_a_blank_amount_cannot_be_confirmed():
    made = sheet(invoice())
    change(made, "value", "")
    assert all(BILL not in mark.choices for mark in marks(made)[0].errors)


def test_several_rows_can_be_confirmed():
    both = item(value=20000), item(value=25000, hsn="6402")
    made = sheet(invoice(), *both, using=BOTH)
    [mark] = marks(made, using=BOTH)[1].errors
    assert (mark.name, mark.choices) == ("Doesn't add up to 2B", (BILL, Choice.REMOVE_ROW))
    confirm_bill(made)
    for row in marks(made, using=BOTH):
        assert row.errors == []
        assert row.notes[0].line.endswith("If 2B is right, correct the rows")


def test_the_bill_has_no_cess():
    made = sheet(invoice(cess=600))
    change(made, "cess", "")
    [mark] = marks(made)[0].errors
    assert (mark.name, mark.choices) == ("Cess missing", (BILL,))
    confirm_bill(made)
    assert errors(made) == []
    made = sheet(invoice(value=10000, tax=1800, cess=600, type=CREDIT))
    change(made, "cess", "")
    [mark] = marks(made)[0].errors
    assert (mark.name, mark.choices) == ("Cess missing", ())


def test_entered_more_than_once():
    made = sheet(invoice(), item(value=40000), item(value=60000, hsn="6402"), using=BOTH)
    change(made, "hsn", "640699", 1, using=BOTH)
    change(made, "category", "Inputs", 1)
    edit.use_2b_amounts(made)
    assert [(row.hsn, row.value, row.total_tax) for row in made.rows] == [
        ("640620", 20000, 3600),
        ("640699", 30000, 5400),
    ]
    assert errors(made) == []


def test_entered_three_times():
    made = sheet(invoice(), item(value=90000), item(value=60000, hsn="6402"), using=BOTH)
    assert errors(made, using=BOTH) == ["Entered more than once?"]
    edit.use_2b_amounts(made)
    assert [row.value for row in made.rows] == [30000, 20000]
    assert errors(made, using=BOTH) == []


@pytest.mark.parametrize(("hsn", "category"), [("640620", "Inputs"), ("6402", "Capital Goods")])
def test_entered_again_with_another_hsn(hsn, category):
    entries = item(rate=12, tax=9000), item(), item(hsn="6402")
    made = sheet(invoice(), *entries, using=BOTH)
    assert len(made.rows) == 3
    [mark] = [one for one in marks(made, using=BOTH)[0].errors if one.field == "hsn"]
    assert mark.name == "Entered more than once?"
    assert "3 times, with different HSNs: 640620 and 6402. Each is 50,000.00" in mark.why
    assert mark.options == (Option("640620", "Inputs"), Option("6402", "Capital Goods"))
    edit.keep_hsn(made, hsn)
    [row] = made.rows
    assert (row.hsn, row.category, row.value, row.total_tax) == (hsn, category, 50000, 9000)
    assert "Entered more than once?" not in errors(made, using=BOTH)


def test_entered_again_without_an_hsn():
    made = sheet(invoice(), item(hsn="6402"), item(hsn="BOX"), using=BOTH)
    [mark] = [one for one in marks(made, using=BOTH)[0].errors if one.field == "hsn"]
    assert "6402 and no HSN" in mark.why
    assert mark.options == (Option("6402", "Capital Goods"),)
    change(made, "hsn", "6402", 1, using=BOTH)  # the client can type it instead
    assert len(made.rows) == 1
    [mark] = marks(made, using=BOTH)[0].errors
    assert mark.choices == (Choice.YES_USE_2B,)


def test_entered_more_than_once_but_it_was_not():
    """The client adds the other item instead."""
    made = sheet(invoice(), item(value=100000))
    assert errors(made) == ["Entered more than once?"]
    edit.add_row(made, made.rows[0])
    assert "Entered more than once?" not in errors(made)


def test_remove_the_match():
    made = sheet(invoice(), item("B/9", hsn="6402", rate=12))
    edit.remove_match(made, LOOKUPS)
    assert (made.match, made.match_removed, made.rows[0].id) == (None, True, 1)
    assert (made.rows[0].hsn, made.rows[0].rate) == ("640620", 18)
    assert errors(made) == marks(made)[0].notes == []


def test_a_register_item_not_on_the_bill_can_be_removed():
    made = sheet(invoice(value=20000, tax=3600), item(value=20000), item(value=30000, hsn="6402"))
    assert "More than 2B" in errors(made)
    edit.remove_row(made, made.rows[1])
    assert errors(made) == []


def test_blanks_are_filled_but_nothing_else():
    made = sheet(invoice(), item(hsn="8703"), using=master())
    lookups = Lookups(master(("8703", "Capital Goods")), {"8703": BlockedAnswer.NO})
    assert edit.fill_blanks(made, lookups) == 1
    assert (made.rows[0].category, made.rows[0].eligible_itc) == ("Capital Goods", 9000)
    other = Lookups(master(("8703", "Inputs")), {"8703": BlockedAnswer.YES})
    assert edit.fill_blanks(made, other) == 0
    assert made.rows[0].category == "Capital Goods"


def test_saving_for_undo_loses_nothing():
    made = sheet(invoice(cess=5), item(value=20000), item(value=30000, hsn="6402"))
    change(made, "date", "x")
    change(made, "value", "1.10")
    assert from_saved(TABLES, to_saved(made)) == made


def test_filling_again_after_filling_changes_nothing():
    for made in (
        sheet(invoice(), item()),
        sheet(invoice(itc_available=None)),
        sheet(invoice(tax=0)),
    ):
        before = to_saved(made)
        edit.follow(made)
        edit.join_alike(made)
        assert to_saved(made) == before


def test_removing_a_row_can_settle_it():
    """The two entries were different bills, and the client removes the wrong one."""
    made = sheet(invoice(), item(value=50000), item(value=50000, hsn="6402"), using=BOTH)
    assert errors(made) == ["Entered more than once?"]
    edit.remove_row(made, made.rows[1])
    assert errors(made) == []
