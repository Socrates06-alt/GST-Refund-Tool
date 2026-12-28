from datetime import date

import pytest

from app.core.dates import Month
from app.setup.claim_period import (
    Period,
    check_earlier_claim,
    check_new_claim,
    last_day_to_claim,
    usual_due_date,
    why_closed,
)
from tests.setup.common import TODAY

JAN, FEB, MAR, APR, MAY = (Month(2025, number) for number in range(1, 6))
DEC = Month(2024, 12)
FILED = Period(Month(2024, 11), JAN, filed=True)
EXPORTED = Period(FEB, FEB, filed=False)


def new(first, last, claims=(), due_dates=None, today=TODAY):
    found = check_new_claim(first, last, claims, due_dates or {}, today)
    return [(finding.name, finding.line) for finding in found]


def earlier(first, last, claims=()):
    return [(f.name, f.line) for f in check_earlier_claim(first, last, claims, TODAY)]


@pytest.mark.parametrize("check", [new, earlier])
def test_errors_in_the_months_themselves(check):
    assert check(None, MAR) == check(MAR, None) == [("Month missing", "Pick both months")]
    assert check(MAR, FEB) == [("Months are reversed", "From must come before To")]
    before = [("Before GST", "It can't be before July 2017")]
    assert check(Month(2017, 6), Month(2017, 8)) == before
    assert check(MAR, Month(2025, 7)) == [("Future month", "This month hasn't come yet")]
    assert check(MAR, Month(2025, 6)) == check(MAR, MAR) == []


def test_the_first_gst_month_is_allowed():
    assert earlier(Month(2017, 7), Month(2017, 7)) == []


def test_one_claim_across_two_financial_years():
    assert new(MAR, MAY, [FILED, EXPORTED]) == []


def test_already_claimed():
    line = "January 2025 is in the claim for November 2024 to January 2025"
    assert new(JAN, MAR, [FILED, EXPORTED]) == [("Already claimed", line)]
    line = "In the claim for February 2025"
    assert earlier(FEB, MAR, [EXPORTED]) == [("Already claimed", line)]


def test_too_early():
    january = [Period(JAN, JAN, filed=True)]
    assert new(DEC, DEC, january) == [("Too early", "A later month is already filed")]
    assert new(MAR, MAR, january) == []  # February is skipped, which is allowed
    # A claim that isn't filed yet closes nothing, and earlier claims may be entered in any order
    assert new(JAN, JAN, [EXPORTED]) == []
    assert earlier(DEC, DEC, january) == []


def test_the_calendar_and_the_claim_agree():
    assert why_closed(MAR, [FILED], TODAY) is None
    assert why_closed(JAN, [FILED], TODAY).name == "Already claimed"
    assert why_closed(Month(2024, 10), [FILED], TODAY).name == "Too early"


def test_time_limit():
    late = ("Time limit over", "More than 2 years from the 3B due date")
    month = Month(2023, 5)  # its 3B was due on 20-06-2023
    assert usual_due_date(month) == date(2023, 6, 20)
    assert new(month, month, today=date(2025, 6, 20)) == []
    assert new(month, month, today=date(2025, 6, 21)) == [late]
    assert new(month, month, due_dates={month: date(2023, 6, 30)}, today=date(2025, 6, 30)) == []


def test_each_month_has_its_own_time_limit():
    first, last, today = Month(2023, 4), Month(2023, 7), date(2025, 6, 25)
    found = check_new_claim(first, last, [], {}, today)
    assert [finding.field for finding in found] == ["042023", "052023"]


def test_a_cleared_due_date():
    assert new(MAR, MAR, due_dates={MAR: None}) == [("Due date missing", "Pick the 3B due date")]


def test_due_dates_at_the_edges():
    assert usual_due_date(DEC) == date(2025, 1, 20)
    assert last_day_to_claim(date(2024, 2, 29)) == date(2026, 2, 28)
