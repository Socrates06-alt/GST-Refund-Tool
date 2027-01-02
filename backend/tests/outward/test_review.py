"""Steps 9 and 10: the errors, and what follows when the client changes something."""

from dataclasses import replace
from decimal import Decimal as D
from random import Random

import pytest

from app.core.dates import Month
from app.core.finding import Refused
from app.outward.review import actions
from app.review.cells import NotAnOption
from app.review.correction import Part
from app.review.listing import Filter
from app.review.marks import Choice
from app.setup.claims import NotAllowed
from app.setup.items import list_items, save_item, upload_items, usable_items
from app.storage.records import Outdated
from tests.outward.review import Review, random_change
from tests.samples import sales as samples
from tests.samples import workbooks
from tests.samples.sales import (
    ASTER,
    BIRCH,
    CASH,
    CEDAR,
    CREDIT,
    DEBIT,
    GLUE,
    SANDAL_A,
    SANDAL_B,
    Sale,
)

NAMELESS = replace(SANDAL_A, name="SANDAL C", hsn="")


def one(number="SF/1", lines=(SANDAL_A,), buyer=ASTER, on="04-03-2025", **more):
    return Sale(buyer, number, on, lines, **more)


@pytest.fixture
def opened(session, store, client):
    def open_claim(sales, lines=None, totals=(), **more):
        return Review(session, store, client, sales, lines, totals, **more)

    return open_claim


@pytest.fixture
def march(opened):
    return opened(samples.march())


def names(review):
    return [mark["name"] for shown in review.page().rows for mark in shown.errors]


def test_a_month_with_nothing_to_correct(march):
    page = march.page()
    assert (page.found, page.counts[Filter.ERRORS], page.suggestions) == (5, 0, 0)
    assert [shown.status for shown in page.rows] == ["Ready"] * 5
    assert march.row("SF/102").invoice.name == "Cedar Trading"


# --- HSN and suggestions ------------------------------------------------------------------


def test_an_item_without_an_hsn(opened):
    """One answer fills every bill with that item, and next month too."""
    bills = [one(), one("SF/2", (NAMELESS,)), one("SF/3", (NAMELESS, GLUE), BIRCH)]
    review = opened(bills)
    [mark] = review.row("SF/2").errors
    assert mark["name"] == "HSN missing"
    assert mark["why"] == "The register has no HSN for SANDAL C."
    assert mark["suggested"] == "640299"
    assert mark["line"] == ("Click Use 640299 if it's right. Every other GENTS item at 12% has it")
    before = review.everything()
    changed = review.type("SF/2", "hsn", "640299")
    assert (changed.also_filled, changed.saved_in) == (1, ["Items"])
    assert names(review) == []
    assert review.items() == {"SANDAL C": "640299"}
    review.undo()
    assert review.everything() == before
    assert review.items() == {}


def test_an_answer_fills_a_later_month(opened):
    opened([one("SF/2", (NAMELESS,))]).type("SF/2", "hsn", "4202")
    later = opened([one("SF/3", (NAMELESS,), on="04-02-2025")], month=Month(2025, 2))
    assert later.amounts("SF/3")[0][0] == "4202"


def test_without_a_suggestion(opened):
    review = opened([one("SF/2", (NAMELESS,)), one("SF/3", (NAMELESS,))])
    [mark] = review.row("SF/2").errors
    assert mark["line"] == "Type it. It's filled on all 2 rows of this item"
    assert "suggested" not in mark
    review.type("SF/2", "hsn", "12")
    assert review.errors("SF/2") == ["HSN invalid"]
    assert review.items() == {}


def test_only_an_hsn_that_was_asked_is_saved(march):
    march.type("SF/103", "hsn", "4202")
    assert march.items() == {}
    assert march.amounts("SF/102")[0][0] == "640299"


def test_a_suggestion_follows_the_other_rows(opened):
    review = opened([one(), one("SF/2", (NAMELESS,))])
    changed = review.type("SF/1", "hsn", "4202")
    assert review.row("SF/2").invoice.id in changed.invoices
    assert review.row("SF/2").errors[0]["suggested"] == "4202"


def test_a_note_is_asked_by_its_buyer(opened):
    bag = replace(SANDAL_A, name="BAG", hsn="4202")
    bills = [one(), one("SF/2", (SANDAL_A, bag), BIRCH)]
    notes = [one("CN/1", kind=CREDIT), one("DN/1", kind=DEBIT, buyer=BIRCH),
             one("CN/2", kind=CREDIT, buyer=CEDAR)]  # fmt: skip
    review = opened([*bills, *notes])
    [mark] = review.row("CN/1").errors
    assert (
        mark["why"] == "GSTR-1 doesn't give the HSN of a credit note. The buyer is Aster Footwear."
    )
    assert mark["suggested"] == "640299"
    [several] = review.row("DN/1").errors
    assert several["name"] == "Choose the HSN"
    assert [option["value"] for option in several["options"]] == ["4202", "640299"]
    [none] = review.row("CN/2").errors
    assert (none["name"], none["line"]) == ("HSN missing", "Type it from the note")


def test_all_suggestions_are_one_change(opened):
    bills = [one(), one("SF/2", (NAMELESS,)), one("SF/3", (NAMELESS,)), one("CN/1", kind=CREDIT)]
    review = opened(bills)
    assert review.page().suggestions == len(review.offers()) == 2
    before = review.everything()
    review.use_suggestions()
    assert (names(review), review.page().suggestions) == ([], 0)
    assert review.items() == {"SANDAL C": "640299"}
    with pytest.raises(NotAllowed):
        review.use_suggestions()
    review.undo()
    assert review.everything() == before


def test_what_a_suggestion_is_and_where_it_goes(opened):
    bills = [one(), one("SF/2", (NAMELESS,)), one("SF/3", (NAMELESS, GLUE))]
    review = opened([*bills, one("CN/1", kind=CREDIT)])
    before = review.everything()
    item, note = review.offers()
    assert (note.item, note.numbers) == ("", ["CN/1"])
    assert (item.item, item.hsns, item.numbers) == ("SANDAL C", ("640299",), ["SF/2", "SF/3"])
    assert item.why == "Every other GENTS item at 12% has it"
    assert review.everything() == before
    review.use_suggestions({item.key: "640299"})
    assert names(review) == ["HSN missing"] == review.errors("CN/1")


def test_one_of_several_can_be_picked(opened):
    bag = replace(SANDAL_A, name="BAG", hsn="4202")
    review = opened([one("SF/2", (SANDAL_A, bag), BIRCH), one("DN/1", kind=DEBIT, buyer=BIRCH)])
    [offer] = review.offers()
    assert (offer.item, offer.document_type, offer.buyer) == ("", "Debit Note", "Birch Stores")
    assert (offer.hsns, offer.numbers) == (("4202", "640299"), ["DN/1"])
    assert review.page().suggestions == 1
    for picked in ({offer.key: "6404"}, {"row 0": "4202"}):
        with pytest.raises(Outdated):
            review.use_suggestions(picked)
    review.use_suggestions({offer.key: "4202"})
    assert (names(review), review.items()) == ([], {})


def test_recheck_fills_what_is_in_items_by_now(opened, session, client):
    from app.outward.review import actions

    review = opened([one("SF/2", (NAMELESS,))])
    save_item(session, client, "Sandal c", "640299")
    assert actions.recheck_all(session, client, review.claim.id) == 1
    assert names(review) == []
    assert len(list_items(session, client)) == 1


def test_an_uploaded_item_is_used_only_when_right(opened, session, client):
    from app.outward.review import actions

    review = opened([one("SF/2", (NAMELESS,))])
    wrong = workbooks.to_bytes(workbooks.items([("SANDAL C", "BOX")]))
    upload_items(session, client, wrong)
    assert actions.recheck_all(session, client, review.claim.id) == 0
    review.type("SF/2", "hsn", "640299")  # saved beside the wrong one
    assert usable_items(session, client) == {"sandal c": "640299"}


def test_two_hsns_for_an_item(opened):
    bills = [one(lines=(NAMELESS,)), one("SF/2", (replace(NAMELESS, hsn="640299"),)),
             one("SF/3", (replace(NAMELESS, hsn="4202"),))]  # fmt: skip
    review = opened(bills)
    [mark] = review.row("SF/1").errors
    assert (mark["name"], mark["why"]) == (
        "Choose the HSN",
        "SANDAL C has 2 HSNs in the register.",
    )
    review.type("SF/1", "hsn", "4202")
    assert names(review) == []


# --- Amounts ------------------------------------------------------------------------------


def test_one_row_that_doesnt_add_up(opened):
    review = opened([one()], [one(lines=(replace(SANDAL_A, amount=900),))])
    [mark] = review.row("SF/1").errors
    assert mark["name"] == "Doesn't add up to GSTR-1"
    assert mark["why"] == (
        "This row has a value of 900.00 and tax of 108.00. GSTR-1 has a value of 1,000.00 and "
        "tax of 120.00. So the value is 100.00 less and the tax is 12.00 less."
    )
    review.choose("SF/1", Choice.USE_GSTR1)
    assert review.amounts("SF/1") == [("640299", 12, 1000, None, 60, 60, None)]
    assert names(review) == []
    review.fill()  # it stays
    assert names(review) == []


def test_several_rows_that_dont_add_up(opened):
    bag = replace(SANDAL_A, name="BAG", hsn="4202", amount=300)
    review = opened([one()], [one(lines=(SANDAL_A, bag))])
    assert review.errors("SF/1") == ["Doesn't add up to GSTR-1"]
    with pytest.raises(NotAllowed):
        review.choose("SF/1", Choice.USE_GSTR1)
    review.remove_row("SF/1", 1)
    assert names(review) == []
    with pytest.raises(NotAllowed):
        review.remove_row("SF/1")


def test_taxes_follow_the_value_and_the_rate(opened):
    review = opened([one(buyer=CEDAR, igst=True)])
    review.type("SF/1", "value", "2000")
    assert review.amounts("SF/1") == [("640299", 12, 2000, 240, None, None, None)]
    review.type("SF/1", "rate", "18")
    assert review.amounts("SF/1")[0][3] == 360
    review.type("SF/1", "rate", "x")
    assert review.errors("SF/1") == ["Tax Rate invalid"]


def test_an_unclear_rate(opened):
    bag = replace(SANDAL_A, name="BAG", hsn="4202", amount=5000, rate=18)
    whole = one(lines=(replace(SANDAL_A, amount=10000), bag))
    lines = (replace(SANDAL_A, amount=10000, rate=5), replace(bag, rate=5))
    review = opened([whole], [one(lines=lines)])
    assert review.errors("SF/1") == ["Rate unclear"]
    [mark] = review.row("SF/1").errors
    assert mark["why"] == (
        "GSTR-1 has this invoice at 12% and 18%. The register's amounts don't fit them."
    )
    assert [option["value"] for option in mark["options"]] == ["12", "18"]
    review.type("SF/1", "rate", "12")
    review.type("SF/1", "rate", "18", place=1)
    assert names(review) == []


def test_rows_that_become_the_same_are_joined(march):
    march.type("SF/101", "hsn", "39201011", place=1)
    assert march.amounts("SF/101") == [
        ("640299", 12, 3000, None, 180, 180, None),
        ("39201011", 18, 1500, None, 135, 135, None),
    ]


def test_cess_on_a_split_rate(opened):
    bag = replace(SANDAL_A, name="BAG", hsn="4202")
    review = opened([one(lines=(SANDAL_A, bag), cess=40)])
    assert review.errors("SF/1") == ["Cess missing"]
    review.type("SF/1", "cess", "40", place=1)
    assert names(review) == []
    review.undo()
    review.type("SF/1", "hsn", "640299", place=1)  # one row, so the cess is clear
    assert review.amounts("SF/1") == [("640299", 12, 2000, None, 120, 120, 40)]


@pytest.mark.parametrize(
    ("column", "typed", "error"),
    [
        ("value", "x", "Taxable Value invalid"),
        ("value", "-5", "Minus amount"),
        ("value", "", "Value missing"),
        ("value", "50", None),
        ("cgst", "", "Tax missing"),
        ("cgst", "90", "CGST and SGST differ"),
        ("igst", "90", "IGST with CGST or SGST"),
        ("number", "", "Number missing"),
        ("number", "SF 1", "Symbol in the number"),
        ("date", "", "Date missing"),
        ("date", "01-04-2025", "Date after the claim"),
        ("date", "01-04-2015", "Date before GST"),
        ("supply_type", "", "Supply type missing"),
        ("supply_type", "B2C-Large", "Only IGST on B2C-Large"),
        ("document_type", "", "Document type missing"),
    ],
)
def test_errors(opened, column, typed, error):
    review = opened([one()])
    review.type("SF/1", column, typed)
    [shown] = review.page().rows
    assert (error or "Doesn't add up to GSTR-1") in [mark["name"] for mark in shown.errors]
    assert all(mark["line"] for mark in shown.errors)


def test_b2c_small_cant_be_picked(march):
    with pytest.raises(NotAnOption):
        march.type("SF/101", "supply_type", "B2C-Small")


# --- Other documents ----------------------------------------------------------------------


def test_the_same_number_twice(opened):
    review = opened([one(), one("SF/2")])
    review.type("SF/2", "number", "SF/1")
    marks = [shown.errors[0] for shown in review.page().rows]
    assert [mark["why"] for mark in marks] == [
        f"The same invoice number is also in row {row}." for row in (2, 1)
    ]
    review.leave_out("SF/1")
    assert names(review) == []


def test_the_same_invoice_in_another_claim(opened):
    opened([one(on="04-02-2025")], month=Month(2025, 2))
    review = opened([one(on="04-02-2025")])
    assert review.errors("SF/1") == ["Same invoice twice"]


def test_notes_with_one_number(opened):
    review = opened([one(), one("N/1", kind=CREDIT), one("N/1", kind=DEBIT)])
    assert "Same note number" in review.errors("N/1")
    assert "Same note number" in review.errors("N/1", 1)


# --- Notes --------------------------------------------------------------------------------


def test_a_close_match(opened):
    review = opened([one("SF/007")], [one("SF-7")])
    assert review.notes("SF/007") == ["Close match"]
    review.choose("SF/007", Choice.REMOVE_MATCH)
    assert review.errors("SF/007") == ["HSN missing"]
    review.fill()  # it isn't matched again
    assert review.errors("SF/007") == ["HSN missing"]


def test_notes_on_the_register(opened):
    review = opened(
        [one(), one("SF/2"), one("SF/3"), one("SF/4")],
        [one(), one(), one("SF/2", (replace(SANDAL_A, rate=18),)), one("SF/3", buyer=BIRCH),
         one("SF/4", igst=True)],
    )  # fmt: skip
    assert review.notes("SF/1") == ["Repeat removed"]
    assert review.notes("SF/2") == ["GSTR-1's tax used"]
    assert review.row("SF/2").notes[0]["why"] == (
        "The register has this invoice at 18%. GSTR-1 has 12%. 1A must match GSTR-1, so the "
        "tool used that."
    )
    assert review.notes("SF/3") == ["Buyer's GSTIN differs"]
    assert review.notes("SF/4") == ["GSTR-1's tax used"]
    assert names(review) == []


def test_changed_details(march):
    march.type("SF/101", "date", "05-03-2025")
    assert march.notes("SF/101", 2) == ["Changed from GSTR-1"]
    assert march.row("SF/101").notes[0]["why"] == (
        "Date is 04-03-2025 in GSTR-1, and was changed here to 05-03-2025."
    )
    march.choose("SF/101", Choice.PUT_BACK_GSTR1)
    assert march.notes("SF/101") == []


# --- Adding and leaving out ---------------------------------------------------------------


def test_adding_a_row(opened):
    review = opened([one(lines=(SANDAL_A, SANDAL_B))], [one()])
    assert review.errors("SF/1") == ["Doesn't add up to GSTR-1"]
    changed = review.add_row("SF/1", hsn="4202", value="2000")
    assert changed.row == review.row("SF/1", 1).row.id
    assert review.amounts("SF/1")[1] == ("4202", 12, 2000, None, 120, 120, None)
    assert names(review) == []
    assert review.row("SF/1", 1).choices == (Choice.REMOVE_ROW,)
    assert review.add_row("SF/1", hsn="640299").joined


@pytest.mark.parametrize(
    ("typed", "expected"),
    [
        ({"number": "SF/9"}, "Not in GSTR-1"),
        ({"number": ""}, "Number missing"),
        ({"number": "SF/2"}, "Left out"),
        ({"document_type": "Credit Note"}, "Not in GSTR-1"),
        ({"hsn": ""}, "HSN missing"),
        ({"rate": ""}, "Rate missing"),
        ({"value": ""}, "Value missing"),
    ],
)
def test_a_wrong_row_is_refused(opened, typed, expected):
    review = opened([one(), one("SF/2")])
    review.leave_out("SF/2")
    with pytest.raises(Refused) as refused:
        review.add_row(**{"number": "SF/1"} | typed)
    assert refused.value.findings[0].name == expected


def test_leaving_out(march):
    before = march.everything()
    march.leave_out("SF/101")
    assert march.row("SF/101").status == "Left out"
    assert march.row("SF/101").choices == (Choice.BRING_BACK,)
    march.leave_out("SF/101", out=False)
    assert march.everything() == before


# --- B2C-Small ----------------------------------------------------------------------------


BAG = replace(SANDAL_A, name="BAG", hsn="4202", amount=500)


def walk_in(*lines):
    return one("C/1", lines, CASH)


def test_b2c_small(opened):
    review = opened([one()], [one(), walk_in(SANDAL_A, GLUE)],
                    [samples.small(1000, 12), samples.small(500, 18)])  # fmt: skip
    assert names(review) == []
    assert review.row("B2COTH").invoice.supply_type == "B2C-Small"
    assert review.row("B2COTH").choices == (Choice.LEAVE_OUT_ROW,)
    with pytest.raises(NotAllowed):
        review.type("B2COTH", "number", "SF/5")
    with pytest.raises(NotAllowed):
        review.leave_out("B2COTH")
    review.leave_out_row(1)
    assert [review.row("B2COTH", place).status for place in (0, 1)] == ["Ready", "Left out"]
    assert review.row("B2COTH", 1).choices == (Choice.BRING_BACK_ROW,)
    review.fill()  # it stays
    assert review.row("B2COTH", 1).left_out
    review.leave_out_row(1, out=False)
    assert review.page().counts[Filter.READY] == 3


def test_b2c_small_with_returns(opened):
    review = opened([one()], [one(), walk_in(SANDAL_A, GLUE, BAG)],
                    [samples.small(1400, 12), samples.small(400, 18)])  # fmt: skip
    assert names(review) == ["B2C-Small doesn't add up"] * 3
    review.choose("B2COTH", Choice.USE_GSTR1, 2)
    assert review.amounts("B2COTH")[2] == ("35069190", 18, 400, None, 36, 36, None)
    with pytest.raises(NotAllowed):  # two items at 12%, so only the client knows
        review.choose("B2COTH", Choice.USE_GSTR1)
    review.type("B2COTH", "value", "900")
    assert names(review) == []


def test_b2c_small_below_zero(opened):
    review = opened([one()], totals=[samples.small(-2000, 12)])
    [mark] = review.row("B2COTH").errors
    assert mark["name"] == "Minus amount"
    assert "GSTR-1's total is -2,000.00" in mark["why"]
    review.leave_out_row()
    assert names(review) == []


def test_b2c_small_without_a_register(opened):
    review = opened([one()], [one()], [samples.small(1000, 12)])
    assert review.errors("B2COTH") == ["HSN missing"]
    review.type("B2COTH", "hsn", "640299")
    review.type("B2COTH", "rate", "18")
    assert set(review.errors("B2COTH")) == {"B2C-Small doesn't add up"}


# --- Filling again ------------------------------------------------------------------------


def test_a_new_gstr1_keeps_what_the_client_changed(opened):
    review = opened([one(), one("SF/2"), one("SF/3")])
    review.type("SF/1", "hsn", "4202")
    review.leave_out("SF/2")
    review.replace_gstr_1([one(), one("SF/2"), one("SF/4")])
    assert review.amounts("SF/1")[0][0] == "4202"
    assert review.row("SF/2").left_out
    assert [shown.invoice.number for shown in review.page().rows] == ["SF/1", "SF/2", "SF/4"]


@pytest.mark.parametrize("seed", range(12))
def test_undo_takes_back_any_change(opened, seed):
    """And checking only what was touched gives the same as checking everything."""
    random = Random(seed)
    bag = replace(SANDAL_A, name="BAG", hsn="4202")
    bills = [*samples.march(), one("SF/7", (NAMELESS, bag), cess=5), one("SF/8", (NAMELESS,)),
             one("CN/1", kind=CREDIT), one("CN/2", kind=CREDIT, buyer=BIRCH)]  # fmt: skip
    in_register = [*bills[:3], one("SF/7", (NAMELESS, bag)), one("SF-8", (NAMELESS,)),
                   walk_in(SANDAL_A, BAG)]  # fmt: skip
    review = opened(bills, in_register, [samples.small(1400, 12)])
    from app.outward.review.recheck import recheck

    steps = []
    for _ in range(12):
        before, last = review.everything(), review.page().last_change
        random_change(review, random)
        if review.page().last_change != last:
            steps.append(before)
        now = review.everything()
        recheck(review.session, review.client, review.claim)
        assert review.everything() == now
    for before in reversed(steps):
        review.undo()
        assert review.everything() == before
    assert review.page().last_change is None


def test_totals_are_exact(opened):
    review = opened([one(lines=(replace(SANDAL_A, amount=1000.55),))])
    assert review.amounts("SF/1")[0][2] == D("1000.55")


def test_the_rate_to_correct_after_the_tax(opened):
    """A new rate changes the tax by itself. Typing GSTR-1's tax again gives back its rate."""
    review = opened([one()])
    assert review.type("SF/1", "rate", "18").correction is None
    assert review.type("SF/1", "cgst", "60").correction is None
    found = review.type("SF/1", "sgst", "60").correction
    assert (found.part, found.now, found.new) == ("rate", 18, 12)
    row = review.row("SF/1").row
    args = review.session, review.client, review.claim.id, row.id, row.version, Part.RATE
    actions.accept_correction(*args)
    assert review.amounts("SF/1") == [("640299", 12, 1000, None, 60, 60, None)]
    assert names(review) == []


def test_no_rate_that_gstr1_does_not_have(opened):
    review = opened([one()])
    review.type("SF/1", "cgst", "25")
    assert review.type("SF/1", "sgst", "25").correction is None


def test_leaving_out_all_of_them(opened):
    review = opened([one(), one("SF/2"), one("SF/3")], totals=[samples.small(1000, 12)])
    for number in ("SF/1", "SF/2", "B2COTH"):
        review.type(number, "cgst", "")
    page = review.page(statuses=["Tax missing"])
    assert (page.found, page.to_leave_out) == (3, 2)  # B2C-Small has no invoice to leave out
    args = review.session, review.client, review.claim.id, ["Tax missing"], "", 2
    actions.leave_out_all(*args)
    assert [row.left_out for row in review.page().rows] == [True, True, False, False]
