from datetime import date
from decimal import Decimal as D

import pytest

from app.lists.gst_rates import RateAnswer, all_rates, judge_rate, rate_from_tax

LAST_OLD_DAY = date(2025, 9, 21)
FIRST_NEW_DAY = date(2025, 9, 22)
MARCH = date(2025, 3, 3)


@pytest.mark.parametrize(
    ("rate", "on", "hsn", "answer"),
    [
        ("12", LAST_OLD_DAY, "6406", RateAnswer.MAIN),
        ("12", FIRST_NEW_DAY, "6406", RateAnswer.WRONG_HSN),
        ("12", FIRST_NEW_DAY, "6904", RateAnswer.SPECIAL),
        ("28", LAST_OLD_DAY, "6406", RateAnswer.MAIN),
        ("28", date(2026, 1, 31), "2402", RateAnswer.SPECIAL),
        ("28", date(2026, 2, 1), "2402", RateAnswer.NOT_LISTED),
        ("40", LAST_OLD_DAY, "8703", RateAnswer.NOT_LISTED),
        ("40", FIRST_NEW_DAY, "8703", RateAnswer.MAIN),
        ("3", MARCH, "7113", RateAnswer.SPECIAL),
        ("3", MARCH, "6406", RateAnswer.WRONG_HSN),
        ("3", MARCH, "", RateAnswer.HSN_NEEDED),
        ("0.1", MARCH, "6406", RateAnswer.SPECIAL),
        ("0.1", MARCH, "996511", RateAnswer.WRONG_HSN),
        ("0.1", date(2017, 10, 22), "6406", RateAnswer.NOT_LISTED),
        ("1.5", date(2022, 7, 17), "7102", RateAnswer.WRONG_HSN),
        ("1.5", date(2022, 7, 18), "7102", RateAnswer.SPECIAL),
        ("18.00", MARCH, "6406", RateAnswer.MAIN),
        ("0", MARCH, "6406", RateAnswer.NOT_LISTED),
        ("15", MARCH, "6406", RateAnswer.NOT_LISTED),
    ],
)
def test_judge_rate(rate, on, hsn, answer):
    assert judge_rate(D(rate), on, hsn) == answer


def test_a_note_may_carry_an_old_rate():
    on = date(2025, 10, 10)
    assert judge_rate(D("12"), on, "6406") == RateAnswer.WRONG_HSN
    assert judge_rate(D("12"), on, "6406", is_note=True) == RateAnswer.MAIN
    # but not a rate that hadn't started yet
    assert judge_rate(D("40"), MARCH, "6406", is_note=True) == RateAnswer.NOT_LISTED


@pytest.mark.parametrize(
    ("value", "tax", "rate"),
    [
        ("48200.00", "8676.00", "18"),
        ("48200.00", "8677.00", "18"),
        ("48200.00", "8677.01", None),
        ("10.00", "1.80", "18"),
        ("20000.00", "3000.00", None),
        ("20000.00", "0.00", None),
        ("0.00", "10.00", None),
    ],
)
def test_rate_from_tax(value, tax, rate):
    assert rate_from_tax(D(value), D(tax), MARCH) == (rate and D(rate))


def test_rate_from_tax_uses_the_date():
    value, tax = D("50000.00"), D("14000.00")
    assert rate_from_tax(value, tax, LAST_OLD_DAY) == D("28")
    assert rate_from_tax(value, tax, date(2026, 2, 1)) is None
    assert rate_from_tax(value, tax, date(2026, 2, 1), is_note=True) == D("28")


def test_equally_near_gives_the_main_rate():
    # 5.5 is as far from 5% as from 6%
    assert rate_from_tax(D("100.00"), D("5.50"), MARCH) == D("5")


def test_every_rate_starts_before_it_ends():
    assert all(r.end is None or r.start <= r.end for r in all_rates())
