from decimal import Decimal as D

import pytest

from app.core.money import add_up, agree, check_amount, read_amount, read_number, tax_at
from app.core.problems import Problem, Unreadable


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        (None, None),
        ("", None),
        ("  ", None),
        (0, D("0.00")),
        (48200, D("48200.00")),
        (0.1 + 0.2, D("0.30")),
        (2.675, D("2.68")),
        ("2.665", D("2.67")),
        ("-2.675", D("-2.68")),
        (1e-7, D("0.00")),
        ("1,23,456.50", D("123456.50")),
        ("₹ 1,000", D("1000.00")),
    ],
)
def test_read_amount(given, expected):
    assert read_amount(given) == expected


@pytest.mark.parametrize("given", ["abc", "12.3.4", "-", "NA", "18%", True, float("nan"), "٣"])
def test_unreadable_amount(given):
    with pytest.raises(Unreadable):
        read_amount(given)


def test_a_rate_is_not_rounded():
    assert read_number(0.125) == D("0.125")


def test_check_amount():
    assert check_amount(None) == Problem.MISSING
    assert check_amount(D("0.00")) is None
    assert check_amount(D("-0.01")) == Problem.MINUS
    assert check_amount(D("999999999999999.99")) is None
    assert check_amount(D("1000000000000000.00")) == Problem.TOO_LONG


def test_one_rupee():
    assert agree(D("100.00"), D("101.00"))
    assert agree(D("101.00"), D("100.00"))
    assert not agree(D("100.00"), D("101.01"))


def test_add_up_is_exact():
    assert add_up(*[D("0.10")] * 10) == D("1.00")
    assert add_up(None, D("9.00"), None) == D("9.00")
    assert add_up() == D("0.00")


def test_tax_at():
    assert tax_at(D("48200.00"), D("12")) == D("5784")
