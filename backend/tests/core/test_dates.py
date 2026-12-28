from datetime import date, datetime

import pytest

from app.core.dates import (
    Month,
    financial_year,
    month_number,
    months_between,
    read_date,
    today_in_india,
    write_date,
)
from app.core.problems import Unreadable

THIRD_OF_MARCH = date(2025, 3, 3)


@pytest.mark.parametrize(
    "given",
    ["03/03/2025", "03-03-2025", "3-Mar-25", "3-March-2025", "3 mar 2025", "03.03.2025",
     datetime(2025, 3, 3, 10, 30), THIRD_OF_MARCH],
)  # fmt: skip
def test_read_date(given):
    assert read_date(given) == THIRD_OF_MARCH


def test_day_comes_first():
    assert read_date("04/03/2025") == date(2025, 3, 4)


@pytest.mark.parametrize(
    "given", ["31-02-2025", "29-02-2025", "03/13/2025", "2025-03-03", "x", 45719]
)
def test_unreadable_date(given):
    with pytest.raises(Unreadable):
        read_date(given)


def test_blank_date():
    assert read_date(None) is None
    assert read_date(" ") is None


def test_write_date():
    assert write_date(THIRD_OF_MARCH) == "03-03-2025"


def test_financial_year():
    assert financial_year(date(2025, 3, 31)) == "2024-25"
    assert financial_year(date(2025, 4, 1)) == "2025-26"
    assert financial_year(date(2099, 4, 1)) == "2099-00"


def test_month_forms():
    march = Month(2025, 3)
    assert Month.read("032025") == Month.read("03-2025") == Month.of(THIRD_OF_MARCH) == march
    assert (march.as_claim, march.as_period, str(march)) == ("032025", "03-2025", "March 2025")


@pytest.mark.parametrize("given", ["132025", "002025", "32025", "2025-03", ""])
def test_unreadable_month(given):
    with pytest.raises(Unreadable):
        Month.read(given)


def test_month_from_2b():
    assert Month.from_2b("March", "2024-25") == Month(2025, 3)
    assert Month.from_2b("November", "2024-25") == Month(2024, 11)
    assert Month.from_2b("April", "2024-25") == Month(2024, 4)
    for period, year in [("Marhc", "2024-25"), ("", "2024-25"), ("March", "2024-26")]:
        with pytest.raises(Unreadable):
            Month.from_2b(period, year)


def test_month_number():
    assert month_number("Mar") == month_number("MARCH") == 3
    with pytest.raises(Unreadable):
        month_number("Ma")


def test_month_days_and_order():
    assert Month(2024, 2).last_day == date(2024, 2, 29)
    assert Month(2025, 12).last_day == date(2025, 12, 31)
    assert Month(2025, 12).next == Month(2026, 1)
    assert Month(2024, 12) < Month(2025, 1)


def test_months_between():
    across_years = [Month(2025, 3), Month(2025, 4), Month(2025, 5)]
    assert months_between(Month(2025, 3), Month(2025, 5)) == across_years
    assert months_between(Month(2025, 3), Month(2025, 3)) == [Month(2025, 3)]
    assert months_between(Month(2025, 3), Month(2025, 2)) == []


def test_today_is_a_date():
    assert type(today_in_india()) is date
