"""Suggesting a category: the three questions, and filling those the client ticks."""

from dataclasses import replace

import pytest

from app.inward.review import actions
from app.inward.review.suggestions import Blank, Suggestions
from app.readers.master import MasterRow
from app.setup.master import add_to_master, upload_master
from app.storage.records import Outdated
from tests.inward.review import BLUEFERN, BOXES, HARBOUR, INVOICES, NORTHGATE, SAMPLE, Review
from tests.samples import workbooks as samples
from tests.samples.workbooks import Item

INPUTS, CAPITAL = "Inputs", "Capital Goods"
ROW = Blank("C", "Supplier C", "640620", "1", ("SOLE",), False)


class Line:
    def __init__(self, group, item, gstin="A", hsn="3506"):
        self.group, self.item, self.gstin, self.hsn = group, item, gstin, hsn


def found(row=ROW, master=(), lines=(), rows=None):
    known = [MasterRow(gstin, "", hsn, category) for gstin, hsn, category in master]
    answer = Suggestions(known, lines).find(row.hsn, rows or [row])
    return answer and (str(answer[0]), answer[1])


def test_a_fixed_asset_comes_first():
    fixed = replace(ROW, fixed_asset=True)
    master = [("A", "640620", INPUTS)]
    assert found(fixed, master) == (CAPITAL, "The register has it under Fixed Asset")
    assert found(rows=[fixed, ROW], master=master) is None  # only one of its rows is


def test_then_the_same_hsn():
    why = "Every other supplier with this HSN in the master has it"
    master = [("A", "640620", INPUTS), ("B", "640620", INPUTS)]
    assert found(master=master) == (INPUTS, why)
    assert found(master=[("A", "64062000", INPUTS)]) is None  # not the same HSN


def test_it_stops_at_an_hsn_with_two_categories():
    master = [("A", "640620", INPUTS), ("B", "640620", CAPITAL), ("A", "3506", INPUTS)]
    lines = [Line("SOLES", "SOLE"), Line("SOLES", "GLUE")]
    assert found(master=master, lines=lines) is None
    assert found(master=master[2:], lines=lines) is not None


def test_then_the_stock_group():
    master = [("A", "3506", INPUTS), ("A", "8452", CAPITAL)]
    lines = [Line("Soles", "sole ", "C", "640620"), Line("SOLES", "GLUE")]
    assert found(master=master, lines=lines) == (
        INPUTS, "Every other Soles item in the master has it"
    )  # fmt: skip
    assert found(master=master, lines=[*lines, Line("SOLES", "MACHINE", hsn="8452")]) is None
    assert found(master=master, lines=[Line("Primary", "SOLE"), Line("Primary", "GLUE")]) is None
    apart = [Line("SOLES", "SOLE", "C", "640620"), Line("GLUES", "GLUE")]
    assert found(master=master, lines=apart) is None


# --- On a claim ---------------------------------------------------------------------------

MACHINE = replace(BOXES, number="BP/4", value=2000, cgst=180, sgst=180)
GLUE = replace(BOXES, number="BP/5", value=3000, cgst=270, sgst=270)
AGAIN = replace(GLUE, number="BP/6")
OTHER = replace(GLUE, supplier=HARBOUR, number="HF/7")
BOUGHT = [
    Item(BLUEFERN, "BP/1", "5-Mar-25", "SOLE", "640620", 1000, 12),
    Item(BLUEFERN, "BP/4", "5-Mar-25", "MACHINE", "8452", 2000, 18, group="Fixed Asset"),
    Item(BLUEFERN, "BP/5", "5-Mar-25", "GLUE", "3506", 3000, 18),
    Item(BLUEFERN, "BP/6", "5-Mar-25", "GLUE", "3506", 3000, 18),
    Item(HARBOUR, "HF/7", "5-Mar-25", "LACE", "5806", 3000, 18, group="LACES"),
]


@pytest.fixture
def review(session, store, client):
    upload_master(session, client, samples.to_bytes(samples.master(SAMPLE.master_rows)))
    review = Review(session, store, client, invoices=[*INVOICES, MACHINE, GLUE, AGAIN, OTHER])
    review.add_register(BOUGHT)
    return review


def offers(review):
    return actions.list_offers(review.session, review.client, review.claim.id)


def use(review, picked):
    return actions.use_suggestions(review.session, review.client, review.claim.id, picked)


def test_what_is_offered(review):
    shown = [(o.supplier, o.hsn, o.category, o.numbers) for o in offers(review)]
    assert shown == [
        (BLUEFERN[0], "640620", INPUTS, ["BP/1"]),
        (BLUEFERN[0], "8452", CAPITAL, ["BP/4"]),
        (BLUEFERN[0], "3506", INPUTS, ["BP/5", "BP/6"]),
    ]
    assert review.page().suggestions == 3  # as many as the list has, not as the rows they fill
    assert review.errors("HF/7") == ["Category missing"]  # asked, as nothing is likely
    review.leave_out("BP/5")
    assert review.page().suggestions == 3


def test_only_those_ticked_are_filled(review):
    before, lists = review.everything(), review.lists()
    *_, glue = offers(review)
    done = use(review, {glue.key: glue.category})
    assert (done.saved_in, done.also_filled) == (["master"], 2)
    assert [review.row(number).row.category for number in ("BP/1", "BP/5", "BP/6")] == [
        "", INPUTS, INPUTS,
    ]  # fmt: skip
    assert (BLUEFERN[1], "3506", INPUTS) in review.lists()[0]
    assert review.page().suggestions == 2
    review.undo()
    assert (review.everything(), review.lists()) == (before, lists)


def test_all_at_once_are_one_change(review):
    use(review, {offer.key: offer.category for offer in offers(review)})
    assert review.page().suggestions == 0
    assert review.row("BP/4").row.category == CAPITAL
    review.undo()
    assert review.page().suggestions == 3


def test_only_what_was_offered(review):
    first, *_ = offers(review)
    for picked in ({first.key: CAPITAL}, {"someone else": INPUTS}):
        with pytest.raises(Outdated):
            use(review, picked)
    row = MasterRow(HARBOUR[1], HARBOUR[0], "640620", CAPITAL)
    add_to_master(review.session, review.client, row)
    with pytest.raises(Outdated):  # the HSN has two categories by now
        use(review, {first.key: first.category})


def test_the_registers_fixed_asset_against_the_master(review):
    """The master already has it as Inputs, so it stays a question in the review."""
    row = MasterRow(NORTHGATE[1], NORTHGATE[0], "8452", INPUTS)
    add_to_master(review.session, review.client, row)
    machine = replace(MACHINE, supplier=NORTHGATE, number="NS/8")
    review.replace_2b([*INVOICES, machine])
    review.add_register([replace(BOUGHT[1], supplier=NORTHGATE, number="NS/8")])
    assert review.errors("NS/8") == ["Inputs or Capital Goods?"]
    assert "NS/8" not in [number for offer in offers(review) for number in offer.numbers]
