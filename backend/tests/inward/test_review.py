"""The Review screen on a saved claim: editing, undo, saved answers and other claims."""

from dataclasses import replace
from random import Random

import pytest
from sqlalchemy import func, select

from app.core.dates import Month
from app.core.finding import Refused
from app.inward.claim import fill_claim
from app.inward.review import actions
from app.inward.review.side import INWARD
from app.lists.blocked_credit import BlockedAnswer
from app.readers.master import MasterRow
from app.review.change import undo
from app.review.correction import Part
from app.review.listing import Filter, open_review
from app.review.marks import Choice
from app.setup.blocked_credit import list_answers, save_answer
from app.setup.claims import NotAllowed, mark_exported
from app.setup.master import add_to_master, upload_master
from app.storage.records import NotFound, Outdated
from app.storage.tables import Change, InwardInvoice
from tests.inward.review import (
    BLUEFERN,
    BOXES,
    CAR,
    HARBOUR,
    INVOICES,
    MARCH,
    NORTHGATE,
    SAMPLE,
    Review,
    random_change,
)
from tests.samples import workbooks as samples
from tests.samples.workbooks import Item
from tests.setup.common import claim_for


@pytest.fixture
def review(session, store, client):
    upload_master(session, client, samples.to_bytes(samples.master(SAMPLE.master_rows)))
    return Review(session, store, client)


# --- Showing ------------------------------------------------------------------------------


def test_the_sheet(review):
    page = review.page()
    assert [(r.serial, r.invoice.number, r.status, r.more) for r in page.rows] == [
        (1, "NS/2207", "Ready", 0),
        (2, "NS/2215", "Ready", 0),
        (3, "NS/2215", "Ready", 0),
        (4, "KA/5481", "Ready", 0),
        (5, "HF-118", "HSN missing", 0),
        (6, "BP/1", "HSN missing", 0),
        (7, "BP/2", "HSN missing", 1),
        (8, "BP/3", "HSN missing", 0),
        (9, "BP/CN/4", "HSN missing", 0),
    ]
    assert page.counts == {Filter.ALL: 9, Filter.ERRORS: 5, Filter.READY: 4}
    assert page.last_change is None


def test_filter_search_and_pages(review):
    found = review.page(only=Filter.ERRORS, start=1, limit=2)
    assert ([r.serial for r in found.rows], found.found) == ([6, 7], 5)
    assert [r.serial for r in review.page(search="harbour").rows] == [5]
    assert [r.serial for r in review.page(search="8480").rows] == [3]
    assert review.page(search="100%").rows == []


def test_kept_rows_stay_whatever_the_filter(review):
    boxes = review.row("BP/2").row.id
    only = {"only": Filter.ERRORS, "statuses": ["Unusual rate"]}
    assert [r.row.id for r in review.page(**only).rows] == [boxes]
    review.type("BP/2", "rate", 15)
    assert review.page(**only).found == 0
    kept = review.page(**only, keep=[boxes])
    assert ([r.row.id for r in kept.rows], kept.found) == ([boxes], 1)
    assert kept.to_correct == ["hsn"]  # its own columns
    assert review.page(search="nothing like this", keep=[boxes]).found == 1
    assert review.page(keep=[boxes]).found == 9


def statuses(review, only):
    return [(one.name, one.count) for one in review.page().statuses[only]]


def test_the_status_filter(review):
    """Each tab offers only what can come under it, and only what the claim has."""
    assert statuses(review, Filter.ALL) == [("HSN missing", 5), ("Unusual rate", 1), ("Ready", 4)]
    assert statuses(review, Filter.ERRORS) == [("HSN missing", 5), ("Unusual rate", 1)]
    assert statuses(review, Filter.READY) == [("Ready", 4)]

    # Found though it's the second error of its row, and its name has a rate in it
    found = review.page(only=Filter.ERRORS, statuses=["Unusual rate"])
    assert [(r.invoice.number, r.status) for r in found.rows] == [("BP/2", "HSN missing")]
    assert review.page(statuses=["Unusual rate"], search="harbour").rows == []

    # Several at once: rows with any of them
    several = ["Unusual rate", "Ready"]
    assert [r.invoice.number for r in review.page(statuses=several).rows] == [
        "NS/2207", "NS/2215", "NS/2215", "KA/5481", "BP/2",
    ]  # fmt: skip

    # A note is under Ready, but not for a row with an error too
    review.type("NS/2207", "name", "Northgate")
    review.type("BP/1", "name", "Bluefern")
    review.leave_out("KA/5481")
    changed = "Changed from 2B"
    assert statuses(review, Filter.READY) == [("Ready", 2), (changed, 1)]
    assert statuses(review, Filter.ALL)[2:] == [("Ready", 2), (changed, 2), ("Left out", 1)]
    assert changed not in dict(statuses(review, Filter.ERRORS))
    for only in Filter:
        for name, count in statuses(review, only):
            assert review.page(only=only, statuses=[name]).found == count, (only, name)


def test_the_columns_to_correct(review):
    """Only those with an error in the rows shown, and what's needed to correct it."""

    def of(**filters):
        return review.page(only=Filter.ERRORS, **filters).to_correct

    assert of() == ["hsn", "rate"]
    assert of(search="BP/1") == ["hsn"]
    assert of(statuses=["Unusual rate"]) == ["hsn", "rate"]  # that row has both
    assert review.page().to_correct == []
    review.type("BP/2", "hsn", "4819")
    assert of(search="BP/2") == ["hsn", "rate", "category"]  # its HSN is needed to pick one

    # An amount can't be corrected without the others. IGST is left out, as the row has none
    review.type("NS/2207", "value", 100)
    assert of(search="NS/2207") == ["rate", "value", "cgst", "sgst"]
    review.type("KA/5481", "hsn", "")  # it has IGST, but no wrong amount
    assert "igst" not in of()
    review.type("NS/2207", "igst", 5)
    assert "igst" in of(search="NS/2207")
    assert of(search="nothing like this") == []


def test_errors_clear_one_by_one(review):
    assert review.errors("BP/2") == ["HSN missing", "Unusual rate 15%"]
    review.type("BP/2", "hsn", "4819")
    assert review.errors("BP/2") == ["Unusual rate 15%", "Category missing"]
    review.type("BP/2", "category", "Inputs")
    assert (review.row("BP/2").status, review.row("BP/2").more) == ("Unusual rate 15%", 0)
    review.type("BP/2", "rate", "15")
    assert review.row("BP/2").status == "Ready"


def test_leaving_out(review):
    review.leave_out("HF-118")
    shown = review.row("HF-118")
    assert (shown.status, shown.choices) == ("Left out", (Choice.BRING_BACK,))
    assert review.page().counts == {Filter.ALL: 9, Filter.ERRORS: 4, Filter.READY: 4}
    with pytest.raises(NotAllowed):
        review.leave_out("HF-118")
    review.leave_out("HF-118", out=False)
    assert review.row("HF-118").status == "HSN missing"


def test_recheck_fills_only_what_is_blank(review):
    review.type("BP/1", "hsn", "4819")
    review.type("BP/3", "hsn", "8703")
    review.type("BP/3", "category", "Capital Goods")
    review.type("NS/2207", "category", "Capital Goods")  # typed, though the master has Inputs
    add_to_master(review.session, review.client, MasterRow(BLUEFERN[1], "", "4819", "Inputs"))
    save_answer(review.session, review.client, "8703", BlockedAnswer.YES)
    args = (review.session, review.client, review.claim.id)
    assert actions.recheck_all(*args) == 2
    assert (review.row("BP/1").status, review.row("BP/1").row.category) == ("Ready", "Inputs")
    assert (review.row("BP/3").status, review.row("BP/3").row.blocked) == ("Ready", "Yes")
    assert review.row("NS/2207").row.category == "Capital Goods"
    assert review.errors("HF-118") == ["HSN missing"]
    review.undo()
    assert (review.row("BP/1").row.category, review.row("BP/3").row.blocked) == ("", "")


# --- Adding rows --------------------------------------------------------------------------


def test_adding_an_item(review):
    changed = review.add_row("NS/2207")
    added = review.row("NS/2207", 1)
    assert (added.row.id, added.serial, added.choices) == (changed.row, 2, (Choice.REMOVE_ROW,))
    row = added.row
    assert (row.cgst, row.sgst, row.total_tax, row.eligible) == (60, 60, 120, "Yes")
    assert added.invoice.gstin == NORTHGATE[1]
    # Its category is new for this supplier, so it's kept for next time
    assert changed.saved_in == ["master"]
    assert (NORTHGATE[1], "4819", "Inputs") in review.lists()[0]
    review.undo()
    assert len(review.page().rows) == 9
    assert (NORTHGATE[1], "4819", "Inputs") not in review.lists()[0]


def test_an_added_row_can_be_removed(review):
    review.add_row("NS/2207")
    added = review.row("NS/2207", 1).row
    args = (review.session, review.client, review.claim.id)
    actions.remove_row(*args, added.id, added.version)
    first = review.row("NS/2207").row
    with pytest.raises(NotAllowed):
        actions.remove_row(*args, first.id, first.version)


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ({"hsn": ""}, ["HSN missing"]),
        ({"hsn": "48", "category": ""}, ["HSN invalid"]),
        ({"category": ""}, ["Category missing"]),
        ({"rate": "x", "value": ""}, ["Tax Rate invalid", "Value missing"]),
        ({"hsn": "8703"}, ["17(5) not answered"]),
        ({"number": "NS/99"}, ["Not in 2B"]),
        ({"gstin": "", "number": ""}, ["GSTIN missing", "Number missing"]),
    ],
)
def test_a_new_row_is_refused_until_it_is_right(review, typed, expected):
    before = review.everything(), review.lists()
    with pytest.raises(Refused) as refused:
        review.add_row("NS/2207", **typed)
    assert [finding.name for finding in refused.value.findings] == expected
    assert (review.everything(), review.lists()) == before
    assert review.page().last_change is None


def test_a_new_row_for_an_invoice_left_out(review):
    review.leave_out("NS/2207")
    with pytest.raises(Refused) as refused:
        review.add_row("NS/2207")
    assert [finding.name for finding in refused.value.findings] == ["Left out"]


def test_a_new_row_never_reaches_another_claim(session, store, client, review):
    """Even if the id of its invoice is sent."""
    bill = replace(BOXES, number="FEB/1", date="10/02/2025")
    february = Review(session, store, client, Month(2025, 2), [bill])
    invoice = february.row("FEB/1").invoice
    typed = {"gstin": invoice.gstin, "number": "FEB/1"}
    assert actions.try_row(session, client, review.claim.id, typed, invoice.id) is None
    assert actions.try_row(session, client, february.claim.id, typed, invoice.id)


def test_a_new_row_like_another_joins_it(review):
    first = review.row("NS/2207").row
    like = {"hsn": first.hsn, "rate": str(first.rate), "category": first.category}
    value = first.value
    changed = review.add_row("NS/2207", **like)
    assert (changed.row, changed.joined) == (first.id, True)
    assert review.row("NS/2207").row.value == value + 1000
    assert len(review.page().rows) == 9


def test_trying_a_row_saves_nothing(review):
    before = review.everything(), review.lists()
    args = (review.session, review.client, review.claim.id)
    typed = {"gstin": NORTHGATE[1].lower(), "number": "ns/2207"}
    invoice, row = actions.try_row(*args, typed | {"hsn": "640620", "rate": "18", "value": "500"})
    assert (invoice.name, row.category, row.cgst, row.blocked) == (NORTHGATE[0], "Inputs", 45, "No")
    assert actions.try_row(*args, typed | {"number": "NS/99"}) is None
    review.session.flush()
    assert (review.everything(), review.lists()) == before


def test_an_old_blank_row_joins_its_invoice(review):
    review.add_old_row()
    assert review.errors("") == ["GSTIN missing", "Number missing"]
    for name, typed in (("hsn", "4819"), ("rate", 12), ("value", 5000), ("gstin", BLUEFERN[1])):
        review.type("", name, typed)
    assert review.errors("") == ["Number missing"]
    review.type("", "number", "bp/2")
    assert review.page().rows[-1].invoice.number == "BP/CN/4"
    row = review.row("BP/2", 1).row
    assert (row.added, row.value, row.cgst, row.eligible) == (True, 5000, 300, "Yes")
    assert "More than 2B" in review.errors("BP/2")


def test_an_invoice_not_in_2b_stays_an_error(review):
    review.add_old_row()
    review.type("", "gstin", BLUEFERN[1])
    review.type("", "number", "BP/77")
    for name, typed in (("hsn", "4819"), ("rate", 12), ("value", 5000), ("category", "Inputs"),
                        ("cgst", 300), ("blocked", "No"), ("eligible", "Yes")):  # fmt: skip
        review.type("BP/77", name, typed)
        assert review.errors("BP/77") == ["Not in 2B"]
    assert (BLUEFERN[1], "4819", "Inputs") not in review.lists()[0]


def test_an_added_row_stays_after_a_new_2b_and_joins_if_it_can(review):
    review.add_old_row()
    review.type("", "gstin", BLUEFERN[1])
    review.type("", "number", "BP/77")
    review.replace_2b(INVOICES[:-1])
    assert review.page().rows[-1].invoice.number == "BP/77"
    review.replace_2b([*INVOICES, replace(BOXES, number="BP/77")])
    assert len([r for r in review.page().rows if r.invoice.number == "BP/77"]) == 2
    assert "Not in 2B" not in review.errors("BP/77")


def test_a_register_row_can_go_only_if_the_invoice_does_not_add_up(review):
    args = (review.session, review.client, review.claim.id)
    assert review.row("NS/2215", 1).choices == (Choice.LEAVE_OUT,)
    second = review.row("NS/2215", 1).row
    with pytest.raises(NotAllowed):
        actions.remove_row(*args, second.id, second.version)
    review.type("NS/2215", "value", 10000)
    second = review.row("NS/2215", 1)
    assert second.errors[-1]["choices"] == []
    assert second.choices == (Choice.REMOVE_ROW, Choice.LEAVE_OUT)
    actions.remove_row(*args, second.row.id, second.row.version)
    assert len(review.page().rows) == 8


# --- Saved answers ------------------------------------------------------------------------


def test_one_category_clears_every_row_of_that_supplier_and_hsn(review):
    review.type("BP/1", "hsn", "4819")
    assert review.lists()[0].count((BLUEFERN[1], "4819", "")) == 0  # it waits for the category
    review.type("BP/2", "hsn", "4819")
    review.type("BP/3", "hsn", "4820")
    result = review.type("BP/1", "category", "Inputs")
    assert (result.saved_in, result.also_filled) == (["master"], 1)
    assert review.row("BP/2").row.category == "Inputs"
    assert review.row("BP/3").row.category == ""
    assert (BLUEFERN[1], "4819", "Inputs") in review.lists()[0]


def test_changing_one_row_does_not_change_the_master(review):
    before = review.lists()
    result = review.type("NS/2207", "category", "Capital Goods")
    assert result.saved_in == []
    assert review.lists() == before


def test_a_wrong_entry_is_not_saved(review):
    before = review.lists()
    review.type("BP/1", "hsn", "4819")
    review.type("BP/1", "category", "Input Services")
    assert review.errors("BP/1") == ["Wrong category"]
    assert review.lists() == before


def test_a_new_hsn_may_give_other_rows_a_choice(review):
    """Rows not touched get "Choose the HSN" as soon as the supplier has two."""
    for number, hsn in (("BP/1", "4819"), ("BP/3", "4820")):
        review.type(number, "hsn", hsn)
        review.type(number, "category", "Inputs")
    assert review.errors("BP/2")[0] == "Choose the HSN"
    assert review.row("BP/2").errors[0]["options"] == [
        {"value": "4819", "category": "Inputs"},
        {"value": "4820", "category": "Inputs"},
    ]
    review.type("BP/1", "category", "Capital Goods")  # one row can differ from the master
    assert review.row("BP/2").errors[0]["options"][0]["category"] == "Inputs"
    review.undo()
    review.undo()
    assert review.errors("BP/2")[0] == "HSN missing"


def test_17_5_answers(review):
    for number in ("BP/1", "BP/3"):
        review.type(number, "hsn", "8703")
        assert "17(5) not answered" in review.errors(number)
    result = review.type("BP/3", "blocked", "Partially")
    assert (result.saved_in, result.also_filled) == (["17(5) list"], 1)
    assert review.lists()[1] == [("8703", BlockedAnswer.PARTIALLY)]
    other = review.row("BP/1").row
    assert (other.blocked, other.eligible, other.eligible_itc) == ("Partially", "Partially", None)
    # Another answer on one row changes only that row
    review.type("BP/1", "blocked", "Yes")
    assert review.lists()[1] == [("8703", BlockedAnswer.PARTIALLY)]
    assert review.row("BP/3").row.blocked == "Partially"
    # Not on the built-in list, so nothing is saved
    review.type("NS/2207", "blocked", "Yes")
    assert len(review.lists()[1]) == 1


def test_next_month_uses_the_saved_answers(review, session, store, client):
    review.type("BP/3", "hsn", "8703")
    review.type("BP/3", "category", "Capital Goods")
    review.type("BP/3", "blocked", "Yes")
    later = replace(CAR, number="BP/90", date="10/02/2025")
    february = Review(session, store, client, Month(2025, 2), [later])
    row = february.row("BP/90")
    assert (row.status, row.row.category, row.row.blocked) == ("Ready", "Capital Goods", "Yes")


# --- Same invoice twice -------------------------------------------------------------------


def test_correcting_a_repeated_number_clears_both(review):
    review.type("BP/1", "number", "bp/2")
    [first, second] = [r for r in review.page().rows if r.invoice.number.upper() == "BP/2"]
    assert first.errors[-1]["why"].endswith("in row 7. It can be claimed only once.")
    assert second.errors[-1]["why"].endswith("in row 6. It can be claimed only once.")
    # The row number follows when rows are added above
    review.add_row("NS/2207")
    assert review.row("BP/2").errors[-1]["why"].endswith("in row 7. It can be claimed only once.")
    review.type("bp/2", "number", "BP/1")
    for number in ("BP/1", "BP/2"):
        assert "Same invoice twice" not in review.errors(number)


def test_leaving_one_out_clears_the_other(review):
    review.type("BP/1", "number", "BP/3")
    invoice = review.row("BP/3").invoice
    actions.leave_out(
        review.session, review.client, review.claim.id, invoice.id, invoice.version, out=True
    )
    assert "Same invoice twice" not in review.errors("BP/3", 1)


def test_the_same_invoice_in_another_claim(session, store, client):
    invoices = [replace(one, date="10/02/2025") for one in (INVOICES[0], BOXES)]
    february = Review(session, store, client, Month(2025, 2), invoices)
    march = Review(session, store, client)
    why = "is also in the February 2025 claim. It can be claimed only once."
    assert march.row("NS/2207").errors[-1]["why"].endswith(why)
    february.leave_out("NS/2207")
    open_review(session, INWARD, client, march.claim.id)
    assert "Same invoice twice" not in march.errors("NS/2207")
    mark_exported(session, client, february.claim.id, february.claim.version)
    open_review(session, INWARD, client, march.claim.id)
    assert "Same invoice twice" in march.errors("BP/1")


# --- Choices ------------------------------------------------------------------------------


def test_only_offered_choices_are_taken(review):
    with pytest.raises(NotAllowed):
        review.choose("NS/2207", Choice.USE_2B)
    review.type("NS/2207", "value", 1)
    review.type("NS/2207", "date", "05-03-2025")
    review.choose("NS/2207", Choice.USE_2B)
    review.choose("NS/2207", Choice.PUT_BACK_DETAILS)
    assert (review.row("NS/2207").status, review.row("NS/2207").row.value) == ("Ready", 48200)
    with pytest.raises(NotAllowed):
        review.choose("NS/2207", Choice.ADD_ROW)


def test_2b_is_wrong(review):
    for name, typed in (("value", 40000), ("cgst", 3600), ("sgst", 3600)):
        review.type("NS/2207", name, typed)
    with pytest.raises(NotAllowed):
        review.choose("NS/2207", Choice.YES_USE_2B)
    review.choose("NS/2207", Choice.USE_BILL)
    shown = review.row("NS/2207")
    assert (shown.errors, shown.status) == ([], "Bill's amounts used")
    review.undo()
    assert review.errors("NS/2207") == ["Doesn't add up to 2B"]
    review.choose("NS/2207", Choice.USE_BILL)

    fill_claim(review.session, review.client, review.claim.id)  # such as after another file
    assert review.errors("NS/2207") == []
    first, *others = INVOICES
    review.replace_2b([replace(first, value=47000), *others])
    assert "NS/2207" in [row.invoice.number for row in review.page(only=Filter.ERRORS).rows]


def test_picking_the_hsn_of_a_bill_entered_again(review):
    box = Item(BLUEFERN, "BP/1", "05/03/2025", "Boxes", "4819", 1000, 12)
    review.add_register([box, replace(box, hsn="4820")])
    assert [r.invoice.number for r in review.page().rows].count("BP/1") == 2
    [mark] = [one for one in review.row("BP/1").errors if one["field"] == "hsn"]
    assert (mark["name"], mark["pick"]) == ("Entered more than once?", Choice.KEEP_HSN)
    for wrong in ("4821", ""):
        with pytest.raises(NotAllowed):
            review.choose("BP/1", Choice.KEEP_HSN, wrong)
    before = review.everything()
    review.choose("BP/1", Choice.KEEP_HSN, "4820")

    def only_row():
        [row] = [r.row for r in review.page().rows if r.invoice.number == "BP/1"]
        return row.hsn, row.value, row.total_tax

    assert only_row() == ("4820", 1000, 120)
    assert review.errors("BP/1") == ["Category missing"]
    review.undo()
    assert review.everything() == before
    review.choose("BP/1", Choice.KEEP_HSN, "4820")
    review.replace_2b(INVOICES)  # the answer stays when the claim is filled again
    assert only_row() == ("4820", 1000, 120)


# --- Undo, and two people -----------------------------------------------------------------


def test_undo_takes_back_the_saved_answer_and_what_it_filled(review):
    first, lists = review.everything(), review.lists()
    for number in ("BP/1", "BP/2"):
        review.type(number, "hsn", "8703")
    review.type("BP/1", "category", "Capital Goods")
    review.type("BP/1", "blocked", "No")
    assert review.lists() != lists
    for _ in range(4):
        review.undo()
    assert review.everything() == first
    assert review.lists() == lists
    assert review.page().last_change is None


def test_undo_of_a_new_supplier_in_the_master(review):
    """That supplier's other rows were given a suggestion, which goes too."""
    review.type("BP/1", "hsn", "996511")
    before = review.everything()
    result = review.type("BP/1", "gstin", HARBOUR[1])
    assert result.saved_in == ["master"]
    assert review.row("HF-118").errors[0]["options"] == [
        {"value": "996511", "category": "Input Services"}
    ]
    review.undo()
    assert review.everything() == before


def test_undo_keeps_an_answer_changed_since(review, session, client):
    review.type("BP/1", "hsn", "8703")
    review.type("BP/1", "blocked", "No")
    [answer] = list_answers(session, client)
    save_answer(session, client, "8703", BlockedAnswer.YES, change=(answer.id, answer.version))
    review.undo()
    assert review.lists()[1] == [("8703", BlockedAnswer.YES)]


@pytest.mark.parametrize("seed", range(4))
def test_any_changes(review, seed):
    """After each, checking only what it touched gives the same as checking everything.

    Undoing all of them gives back exactly the first sheet and lists.
    """
    random, steps = Random(seed), [(review.everything(), review.lists())]
    while len(steps) < 30:
        try:
            changed = random_change(review, random)
        except NotAllowed:
            continue
        if changed is None:
            continue
        now = review.everything()
        open_review(review.session, INWARD, review.client, review.claim.id)
        assert review.everything() == now
        steps.append((now, review.lists()))
    for expected in steps[-2::-1]:
        review.undo()
        assert (review.everything(), review.lists()) == expected
    assert review.session.scalar(select(func.count()).select_from(Change)) == 0


def test_two_people_at_once(review):
    shown = review.row("BP/1")
    row, seen = shown.row.id, shown.row.version
    invoice, seen_invoice = shown.invoice.id, shown.invoice.version
    args = (review.session, review.client, review.claim.id)
    actions.change_cell(*args, row, seen, "hsn", "4819")
    with pytest.raises(Outdated):
        actions.change_cell(*args, row, seen, "hsn", "4820")
    actions.change_cell(*args, row, seen_invoice, "name", "Bluefern")
    with pytest.raises(Outdated):
        actions.leave_out(*args, invoice, seen_invoice, out=True)
    last = review.page().last_change
    review.type("BP/3", "hsn", "4819")
    with pytest.raises(Outdated):
        undo(review.session, INWARD, review.client, review.claim.id, last)


def test_another_clients_claim_is_not_found(review, other_client):
    shown = review.row("BP/1")
    with pytest.raises(NotFound):
        actions.change_cell(
            review.session, other_client, review.claim.id, shown.row.id, 1, "hsn", "1"
        )
    other = claim_for(review.session, other_client, Month(2025, 3))
    other.needs_filling = False
    review.session.flush()
    args = (review.session, other_client, other.id)
    with pytest.raises(NotFound):
        actions.change_cell(*args, shown.row.id, shown.row.version, "hsn", "4819")
    with pytest.raises(NotFound):
        actions.leave_out(*args, shown.invoice.id, shown.invoice.version, out=True)


def test_only_a_filled_draft_can_be_edited(review):
    review.claim.needs_filling = True
    review.session.flush()
    with pytest.raises(NotAllowed):
        review.add_row("NS/2207")
    review.claim.needs_filling = False
    review.session.flush()
    mark_exported(review.session, review.client, review.claim.id, review.claim.version)
    with pytest.raises(NotAllowed):
        review.add_row("NS/2207")


def test_filling_again_ends_undo_but_keeps_the_changes(review):
    review.type("BP/1", "hsn", "4819")
    review.leave_out("BP/3")
    review.replace_2b([*INVOICES, replace(BOXES, number="BP/9")])
    assert review.page().last_change is None
    assert review.row("BP/1").row.hsn == "4819"
    assert review.row("BP/3").status == "Left out"
    assert review.session.scalar(select(func.count()).select_from(InwardInvoice)) == 9


def test_an_added_row_is_kept_after_a_new_2b(review):
    review.add_row("BP/1")
    review.replace_2b([*INVOICES, replace(BOXES, number="BP/9")])
    assert review.row("BP/1", 1).row.added


def test_undo_brings_the_error_back_on_both(review):
    review.type("BP/1", "number", "BP/3")
    review.type("BP/3", "number", "BP/1")
    assert "Same invoice twice" not in review.errors("BP/3")
    review.undo()
    assert "Same invoice twice" in review.errors("BP/3")
    assert "Same invoice twice" in review.errors("BP/3", 1)


def test_the_same_invoice_of_another_client_is_no_error(review, session, client, other_client):
    """Two clients can't really have it, but one must never see anything of the other."""
    theirs = claim_for(session, other_client, MARCH)
    invoice = session.get(InwardInvoice, review.row("BP/1").invoice.id)
    copied = {c.name: getattr(invoice, c.name) for c in InwardInvoice.__table__.columns}
    del copied["id"]
    session.add(InwardInvoice(**copied | {"claim_id": theirs.id, "document_id": None}))
    session.flush()
    open_review(session, INWARD, client, review.claim.id)
    assert "Same invoice twice" not in review.errors("BP/1")


def test_undo_clears_the_error_on_the_other(review):
    review.type("BP/1", "number", "BP/3")
    review.undo()
    assert "Same invoice twice" not in review.errors("BP/3")


# --- Value, rate and tax together ---------------------------------------------------------


def suggested(changed):
    found = changed.correction
    return found and (found.part, found.new)


def use(review, number, part, place=0):
    row = review.row(number, place).row
    args = review.session, review.client, review.claim.id, row.id, row.version, Part(part)
    return actions.accept_correction(*args)


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ([("rate", 12)], [("tax", 5784)]),
        ([("value", 40000)], [("tax", 7200)]),
        ([("cgst", 1205), ("sgst", 1205)], [None, ("rate", 5)]),
        ([("value", 40000), ("cgst", 2400), ("sgst", 2400)], [("tax", 7200), None, ("rate", 12)]),
        ([("value", 40000), ("rate", 12)], [("tax", 7200), ("tax", 4800)]),
        ([("rate", 12), ("value", 40000)], [("tax", 5784), ("tax", 4800)]),
        ([("rate", 28)], [None]),  # more than 2B
        ([("rate", 15)], [None]),  # not a GST rate
        ([("cgst", 2000), ("sgst", 2000)], [None, None]),  # 8.3%
        # The rate and the tax were both typed, so the value may be wrong
        ([("rate", 12), ("cgst", 1205), ("sgst", 1205)], [("tax", 5784), None, None]),
        ([("cgst", 1205), ("sgst", 1205), ("rate", 12)], [None, ("rate", 5), None]),
        ([("hsn", "4819"), ("value", "x"), ("rate", 12)], [None] * 3),
    ],
)
def test_what_to_correct_too(review, typed, expected):
    assert [suggested(review.type("NS/2207", *one)) for one in typed] == expected


def test_accepting_it(review):
    before = review.everything()
    review.type("NS/2207", "rate", 12)
    use(review, "NS/2207", "tax")
    row = review.row("NS/2207").row
    assert (row.cgst, row.sgst, row.igst, row.total_tax) == (2892, 2892, None, 5784)
    assert review.errors("NS/2207") == ["Doesn't add up to 2B"]  # until the client confirms it
    assert suggested(review.type("NS/2207", "rate", 5)) == ("tax", 2410)  # it can be changed again
    for _ in range(3):
        review.undo()
    assert review.everything() == before

    for head in ("cgst", "sgst"):
        review.type("NS/2207", head, 1205)
    use(review, "NS/2207", "rate")
    row = review.row("NS/2207").row
    assert (row.rate, row.cgst, row.sgst) == (5, 1205, 1205)
    with pytest.raises(NotAllowed):
        use(review, "NS/2207", "rate")  # they agree by now


def test_igst_stays_igst(review):
    assert suggested(review.type("KA/5481", "rate", 12)) == ("tax", 3000)
    use(review, "KA/5481", "tax")
    row = review.row("KA/5481").row
    assert (row.igst, row.cgst, row.sgst) == (3000, None, None)


def test_a_credit_note_never_has_less_tax_than_2b(review):
    assert suggested(review.type("BP/CN/4", "rate", 5)) is None
    assert suggested(review.type("BP/CN/4", "rate", 18)) == ("tax", 270)


def test_an_unusual_rate(review):
    """The rate was calculated from 2B's tax, so the right one doesn't agree with that tax."""
    assert review.row("BP/2").row.rate == 15
    assert suggested(review.type("BP/2", "rate", 12)) == ("tax", 1200)


def test_several_rows_need_only_the_rate(review):
    """With a new value or rate their tax is calculated."""
    assert suggested(review.type("NS/2215", "value", 4000)) is None
    assert suggested(review.type("NS/2215", "cgst", 100)) is None
    assert suggested(review.type("NS/2215", "sgst", 100)) == ("rate", 5)
    use(review, "NS/2215", "rate")
    row = review.row("NS/2215").row
    assert (row.rate, row.cgst, row.sgst) == (5, 100, 100)


def test_nothing_for_an_invoice_left_out(review):
    review.leave_out("NS/2207")
    assert suggested(review.type("NS/2207", "rate", 12)) is None


# --- Leaving out many together ------------------------------------------------------------

FREIGHT = [
    samples.Invoice(HARBOUR, f"HF/{n}", "05/03/2025", 1000 * n, reverse_charge="Yes")
    for n in range(1, 4)
]


def leave_out_all(review, count, statuses=("Tax missing",), search=""):
    args = review.session, review.client, review.claim.id, statuses, search, count
    return actions.leave_out_all(*args)


def test_leaving_out_all_without_tax(session, store, client):
    review = Review(session, store, client, invoices=[*INVOICES, *FREIGHT])
    before = review.everything()

    def found(*statuses, **more):
        return review.page(statuses=statuses, **more).to_leave_out

    assert found("Tax missing") == found("Tax missing", only=Filter.ERRORS) == 3
    assert found("Tax missing", search="HF/2") == 1
    # Not if any of them has to be corrected instead, or nothing is picked
    assert found() == found("HSN missing") == found("Tax missing", "HSN missing") == 0
    assert found("Ready") == found("Left out") == 0

    with pytest.raises(Outdated):  # there's another one since it was asked
        leave_out_all(review, 2)
    with pytest.raises(NotAllowed):
        leave_out_all(review, 6, ("HSN missing",))
    leave_out_all(review, 3)
    left_out = [row.invoice.number for row in review.page().rows if row.left_out]
    assert left_out == ["HF/1", "HF/2", "HF/3"]
    assert found("Tax missing") == 0
    review.undo()
    assert review.everything() == before
