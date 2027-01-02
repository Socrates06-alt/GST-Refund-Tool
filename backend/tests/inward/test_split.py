"""Splitting an invoice with two rates into two rows, from 2B's totals."""

from dataclasses import replace
from decimal import Decimal as D
from random import Random

import pytest

from app.core.amounts import Amounts, total
from app.core.finding import Refused
from app.core.money import to_paisa
from app.inward.review import actions
from app.inward.review.split import rates_to_split, split_amounts
from app.review.marks import Choice
from app.setup.claims import NotAllowed
from app.storage.records import Outdated
from tests.inward.common import CREDIT, invoice, item, sheet
from tests.inward.review import INVOICES, MIXED, Review

BOX = {"rate": "12", "hsn": "4819", "category": "Inputs"}
TAPE = {"rate": "18", "hsn": "3919", "category": "Inputs"}


@pytest.fixture
def review(session, store, client):
    return Review(session, store, client)


def split(review, *items, number="BP/2", action=actions.split):
    shown = review.row(number).invoice
    args = review.session, review.client, review.claim.id, shown.id, shown.version
    return action(*args, items)


# --- The amounts --------------------------------------------------------------------------


def halves(value, half):
    return Amounts(D(value), cgst=D(half), sgst=D(half))


def test_a_bill_at_5_and_18():
    whole = halves("17822.00", "718.55")
    assert split_amounts(whole, D(5), D(18)) == [
        halves("13622.00", "340.55"),
        halves("4200.00", "378.00"),
    ]


def test_igst_stays_igst():
    whole = Amounts(D("17822.00"), igst=D("1437.10"))
    assert [part.igst for part in split_amounts(whole, D(5), D(18))] == [D("681.10"), D("756.00")]


def test_any_bill_with_two_rates():
    """Together they're 2B's amounts exactly, and each is within a few paise of the bill."""
    random = Random(3)
    for _ in range(2000):
        low, high = sorted(random.sample([5, 12, 18, 28], 2))
        bill = []
        for rate in (low, high):
            value = D(random.randrange(10_00, 500_000_00)) / 100
            half = to_paisa(value * rate / 200)
            bill.append(Amounts(value, cgst=half, sgst=half))
        whole = total(bill)
        parts = split_amounts(whole, D(low), D(high))
        assert total(parts) == whole
        for part, real in zip(parts, bill, strict=True):
            assert abs(part.value - real.value) <= 1
            assert part.agrees_with(real)
            assert part.cgst == part.sgst


# --- When it's offered --------------------------------------------------------------------


def test_the_rates_to_pick_from():
    found = rates_to_split(sheet(invoice(tax=7375)))  # 14.75%
    assert found.lower[-4:] == (D(5), D(6), D("7.5"), D(12))
    assert found.higher == (D(18), D(28))


@pytest.mark.parametrize(
    "made",
    [
        sheet(invoice(tax=7375), item()),  # in the register
        sheet(invoice(tax=7375, type=CREDIT)),  # may be in it
        sheet(invoice(tax=7375, cess=10)),
        sheet(invoice(tax=17500)),  # 35%, above every rate
        sheet(invoice(tax=0)),
        sheet(invoice(value=0)),
        sheet(invoice(cgst=D(3000), sgst=D(4375))),
    ],
)
def test_when_it_cannot_be_split(made):
    assert rates_to_split(made) is None


def test_only_if_it_is_offered(review):
    assert Choice.SPLIT in review.row("BP/2").errors[-1]["choices"]
    with pytest.raises(NotAllowed):
        split(review, BOX, TAPE, number="BP/1")  # a real rate
    with pytest.raises(NotAllowed):
        split(review, BOX, TAPE | {"rate": "12"})  # not above 15%
    with pytest.raises(NotAllowed):
        split(review, TAPE, BOX)
    review.type("BP/2", "rate", "18")
    with pytest.raises(NotAllowed):
        split(review, BOX, TAPE)


# --- On a saved claim ---------------------------------------------------------------------


def test_trying_saves_nothing(review):
    before = review.everything()
    made = split(review, BOX, {"rate": ""}, action=actions.try_split)
    assert [row.value for row in made.invoice.rows] == [None, None]
    made = split(review, {"rate": "12"}, {"rate": "18"}, action=actions.try_split)
    assert [(row.value, row.cgst) for row in made.invoice.rows] == [(5000, 300), (5000, 450)]
    review.session.expire_all()
    assert review.everything() == before


def test_splitting(review):
    changed = split(review, BOX, TAPE)
    rows = [review.row("BP/2", place) for place in (0, 1)]
    assert [(r.row.rate, r.row.value, r.row.cgst, r.row.sgst, r.row.hsn) for r in rows] == [
        (12, 5000, 300, 300, "4819"),
        (18, 5000, 450, 450, "3919"),
    ]
    assert [r.status for r in rows] == ["Ready", "Ready"]
    assert changed.row == rows[1].row.id
    assert changed.saved_in == ["master"]  # both categories, and it's said once
    review.replace_2b(INVOICES)  # once the files are read again, they stay
    assert [review.row("BP/2", place).row.id for place in (0, 1)] == [r.row.id for r in rows]


def test_undoing_a_split(review):
    before, lists = review.everything(), review.lists()
    split(review, BOX, TAPE)
    review.undo()
    assert (review.everything(), review.lists()) == (before, lists)


def test_refused_until_both_are_right(review):
    with pytest.raises(Refused) as refused:
        split(review, {"rate": "12", "hsn": "4819"}, {"hsn": "12"})
    assert {(f.name, f.field) for f in refused.value.findings} == {
        ("Category missing", "category_1"),
        ("Rate missing", "rate_2"),
        ("HSN invalid", "hsn_2"),
    }


def test_after_someone_else_changed_it(review):
    shown = review.row("BP/2").invoice
    args = review.session, review.client, review.claim.id, shown.id, shown.version + 1
    with pytest.raises(Outdated):
        actions.split(*args, [BOX, TAPE])


def test_an_invoice_between_states(session, store, client):
    sent = replace(MIXED, number="BP/9", cgst=0, sgst=0, igst=1500)
    review = Review(session, store, client, invoices=[*INVOICES, sent])
    split(review, BOX, TAPE, number="BP/9")
    rows = [review.row("BP/9", place).row for place in (0, 1)]
    assert [(row.igst, row.cgst) for row in rows] == [(600, None), (900, None)]
