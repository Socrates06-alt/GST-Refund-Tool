import pytest

from app.core.document_number import check_number, clean_number, loose_number
from app.core.problems import Problem


@pytest.mark.parametrize(
    ("number", "problem"),
    [
        ("SF/007/24-25", None),
        ("1", None),
        ("10", None),
        ("A234567890123456", None),
        ("A2345678901234567", Problem.TOO_LONG),
        ("", Problem.MISSING),
        ("0", Problem.MISSING),
        ("0/0-", Problem.MISSING),
        ("SF 007", Problem.SYMBOL),
        ("SF_007", Problem.SYMBOL),
        ("SF\\007", Problem.SYMBOL),
    ],
)
def test_check_number(number, problem):
    assert check_number(number) == problem


def test_clean_number():
    assert clean_number(1024.0) == "1024"
    assert clean_number(" SF/007 ") == "SF/007"


@pytest.mark.parametrize("other", ["sf-7-24 25", "SF 007/24-25", "SF0007/24/25"])
def test_same_loosely(other):
    assert loose_number(other) == loose_number("SF/007/24-25")


def test_different_loosely():
    assert loose_number("SF/7") != loose_number("SF/70")
    assert loose_number("SF/7") != loose_number("SG/7")
    assert loose_number("SF/0") != loose_number("SF/")
