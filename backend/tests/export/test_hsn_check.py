"""1A beside the HSN summary of GSTR-1."""

from dataclasses import replace

import pytest

from app.export.hsn_check import check_hsns, same_hsn
from app.setup.upload import list_files
from tests.outward.review import Review
from tests.samples.sales import ASTER, BIRCH, CREDIT, SANDAL_A, Sale

BAG = replace(SANDAL_A, name="BAG", hsn="42022210", amount=500)
BILLS = [
    Sale(ASTER, "SF/1", "04-03-2025", (replace(SANDAL_A, amount=1000), BAG)),
    Sale(BIRCH, "CN/1", "08-03-2025", (replace(SANDAL_A, amount=400),), kind=CREDIT),
]


@pytest.mark.parametrize(
    ("hsn", "counted_under"),
    [
        ("640299", "640299"),
        ("64029990", "640299"),  # the longest one it starts with
        ("42022210", "4202"),
        ("3506", "35069190"),  # the only one that starts with it
        ("8703", "8703"),  # not in the summary
        ("7210", "7210"),  # could be either
        ("", ""),
    ],
)
def test_which_hsn_it_is_counted_under(hsn, counted_under):
    filed = ["6402", "640299", "4202", "35069190", "72101110", "72101190"]
    assert same_hsn(hsn, filed) == counted_under


@pytest.fixture
def opened(session, store, client):
    return lambda *args, **more: Review(session, store, client, *args, **more)


def check(review):
    files = list_files(review.session, review.claim)
    return [
        (line.hsn, float(line.in_gstr1), float(line.in_1a), line.agrees)
        for line in check_hsns(review.session, review.claim, files)
    ]


def test_a_note_with_no_hsn_and_then_the_wrong_one(opened):
    review = opened(BILLS, hsns=[("640299", 12, 600), ("4202", 12, 500)])
    # Its own line, until the client fills it
    assert check(review) == [
        ("", 0, -400, False), ("640299", 600, 1000, False), ("4202", 500, 500, True),
    ]  # fmt: skip
    review.type("CN/1", "hsn", "42022210")
    assert check(review) == [("4202", 500, 100, False), ("640299", 600, 1000, False)]
    review.type("CN/1", "hsn", "640299")
    assert check(review) == [("4202", 500, 500, True), ("640299", 600, 600, True)]


def test_what_is_left_out_is_not_in_1a(opened):
    review = opened(BILLS[:1], hsns=[("640299", 12, 1000.9), ("4202", 12, 500), ("99", 18, 70)])
    assert check(review) == [
        ("99", 70, 0, False), ("4202", 500, 500, True), ("640299", 1000.9, 1000, True),
    ]  # fmt: skip
    review.leave_out("SF/1")
    assert [line[2] for line in check(review)] == [0, 0, 0]


def test_without_a_summary(opened):
    """As in a file uploaded before the tool read it."""
    assert check(opened(BILLS)) == []
