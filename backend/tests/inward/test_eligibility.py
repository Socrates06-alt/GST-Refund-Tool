from decimal import Decimal as D

import pytest

from app.core.source import Source
from app.lists.blocked_credit import BlockedAnswer
from tests.inward.common import CREDIT, DEBIT, fill, invoice, item, master

NO, YES, PARTIALLY = BlockedAnswer
CARS = master(("8703", "Inputs"))


def eligibility(filled):
    return [(e.blocked, e.eligible, e.eligible_itc) for _, e in filled.rows]


@pytest.mark.parametrize(
    ("answer", "available", "eligible", "amount"),
    [
        (NO, True, "Yes", 9000),
        (YES, True, "No", 0),
        (PARTIALLY, True, "Partially", None),
        (NO, False, "No", 0),
        (YES, False, "No", 0),
        (PARTIALLY, False, "No", 0),
        (NO, None, "", None),
        (YES, None, "", None),
        (PARTIALLY, None, "", None),
    ],
)
def test_every_answer(answer, available, eligible, amount):
    filled = fill(invoice(itc_available=available), using=CARS, answers={"8703": answer})
    assert eligibility(filled) == [(answer, eligible, amount)]


def test_where_the_answer_comes_from():
    saved = fill(invoice(), using=CARS, answers={"8703": YES})
    assert saved.rows[0][1].sources["blocked"] is Source.SAVED_ANSWER
    assert eligibility(fill(invoice(), using=CARS)) == [("", "", None)]  # to be asked
    assert eligibility(fill(invoice())) == [("No", "Yes", 9000)]  # not on any list
    # A saved answer is used even if the HSN isn't on the built-in list
    assert eligibility(fill(invoice(), answers={"640620": YES})) == [("Yes", "No", 0)]


def test_a_blank_hsn_waits():
    assert eligibility(fill(invoice(), using=master())) == [("", "", None)]
    unavailable = fill(invoice(itc_available=False), using=master())
    assert eligibility(unavailable) == [("", "No", 0)]


def note(declared=None, reduced=None, kind=CREDIT):
    return invoice(
        value=10000, tax=1800, type=kind, itc_to_be_reduced=reduced,
        declared_reduction=None if declared is None else D(declared),
    )  # fmt: skip


@pytest.mark.parametrize(
    ("two_b", "expected"),
    [
        (note(1000, True), ("No", "Partially", 1000)),
        (note(1000), ("No", "Partially", 1000)),
        (note(), ("No", "Yes", 1800)),
        (note(1800, True), ("No", "Yes", 1800)),
        (note(1000, kind=DEBIT), ("No", "Yes", 1800)),
        # 2B says ITC isn't to be reduced: not decided yet, so it's left for the client
        (note(0, False), ("No", "", None)),
        (note(None, False), ("No", "", None)),
    ],
)
def test_declared_reduction(two_b, expected):
    assert eligibility(fill(two_b)) == [expected]


def test_a_split_note_leaves_each_share_to_be_typed():
    items = item(value=4000), item(value=6000, hsn="6402")
    assert eligibility(fill(note(1000), *items)) == [("No", "Partially", None)] * 2


def test_a_blocked_note_ignores_the_declared_amount():
    assert eligibility(fill(note(1000), answers={"640620": YES})) == [("Yes", "No", 0)]
