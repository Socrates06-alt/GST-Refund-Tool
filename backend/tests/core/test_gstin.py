import pytest

from app.core.gstin import check_digit, check_gstin, clean_gstin
from app.core.problems import Problem

GOOD = "32AAAAS0009S1ZJ"


def test_check_digit():
    assert check_digit("32AAAAS0009S1Z") == "J"
    assert check_digit("27AAPFU0939F1Z") == "V"  # the example commonly given for the formula


@pytest.mark.parametrize(
    ("gstin", "problem"),
    [
        (GOOD, None),
        ("", Problem.MISSING),
        ("32AAAAS0009S1Z", Problem.INVALID),
        ("32AAAAS0009S1ZJJ", Problem.INVALID),
        ("32AAA1S0009S1ZJ", Problem.INVALID),
        ("32AAAAS0009S1Z0", Problem.MISTYPED),
        ("32AAAAS0090S1ZJ", Problem.MISTYPED),
        ("٣٢AAAAS0009S1ZJ", Problem.INVALID),
    ],
)
def test_check_gstin(gstin, problem):
    assert check_gstin(gstin) == problem


def test_any_single_wrong_character_is_caught():
    for place in range(15):
        for character in "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ":
            if character != GOOD[place]:
                assert check_gstin(GOOD[:place] + character + GOOD[place + 1 :]) is not None


def test_clean_gstin():
    assert clean_gstin(" 32aaaas 0009s1zj ") == GOOD
    assert clean_gstin(None) == ""
