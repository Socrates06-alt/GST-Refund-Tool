from datetime import date

from app.core.dates import Month
from app.setup.claim_period import (
    Period,
    check_earlier_claim,
    check_picked_months,
    check_time_limit,
    last_day_to_claim,
    usual_due_date,
    why_closed,
)
from tests.setup.common import TODAY

JAN, FEB, MAR = (Month(2025, number) for number in range(1, 4))
DEC = Month(2024, 12)
FILED = Period(Month(2024, 11), JAN, filed=True)
EXPORTED = Period(FEB, FEB, filed=False)


def new(month, claims=(), today=TODAY):
    found = why_closed(month, claims, today)
    return found and (found.name, found.line)


def earlier(first, last, claims=()):
    return [(f.name, f.line) for f in check_earlier_claim(first, last, claims, TODAY)]


def test_errors_in_the_months_themselves():
    assert earlier(None, MAR) == earlier(MAR, None) == [("Month missing", "Pick both months")]
    assert earlier(MAR, FEB) == [
        ("Months are reversed", "The first month must come before the last")
    ]
    before = ("Before GST", "GST began in July 2017")
    assert earlier(Month(2017, 6), Month(2017, 8)) == [before]
    assert new(Month(2017, 6)) == before
    future = ("Future month", "This month hasn't come yet")
    assert earlier(MAR, Month(2025, 7)) == [future]
    assert new(Month(2025, 7)) == future
    assert earlier(MAR, Month(2025, 6)) == earlier(MAR, MAR) == []
    assert new(Month(2025, 6)) is None


def test_the_first_gst_month_is_allowed():
    assert earlier(Month(2017, 7), Month(2017, 7)) == []


def test_already_claimed():
    line = "Remove this 2B, or check the November 2024 to January 2025 claim"
    assert new(JAN, [FILED, EXPORTED]) == ("Already claimed", line)
    assert new(MAR, [FILED, EXPORTED]) is None
    line = "Pick other months, or check the February 2025 claim"
    assert earlier(FEB, MAR, [EXPORTED]) == [("Already claimed", line)]


def test_picked_months():
    def picked(first, last):
        return [(f.name, f.line) for f in check_picked_months(first, last, [FILED], TODAY)]

    assert picked(FEB, MAR) == []
    assert picked(None, MAR) == [("Month missing", "Pick both months")]
    line = "Pick other months, or check the November 2024 to January 2025 claim"
    assert picked(JAN, MAR) == [("Already claimed", line)]
    early = Month(2024, 10)
    line = "A later month is filed, so this one can't be claimed"
    assert picked(early, early) == [("Too early", line)]


def test_too_early():
    january = [Period(JAN, JAN, filed=True)]
    assert new(DEC, january) == (
        "Too early",
        "A later month is filed, so this one can't be claimed",
    )
    assert new(MAR, january) is None  # February is skipped, which is allowed
    # A claim that isn't filed yet closes nothing, and earlier claims may be entered in any order
    assert new(JAN, [EXPORTED]) is None
    assert earlier(DEC, DEC, january) == []


def test_time_limit():
    month = Month(2023, 5)  # its 3B was due on 20-06-2023
    due = usual_due_date(month)
    assert due == date(2023, 6, 20)
    assert check_time_limit(month, due, date(2025, 6, 20)) is None
    late = check_time_limit(month, due, date(2025, 6, 21))
    assert (late.name, late.line) == (
        "Time barred",
        "It's more than 2 years since the 3B due date",
    )
    assert late.field == "052023"
    assert check_time_limit(month, date(2023, 6, 30), date(2025, 6, 30)) is None


def test_a_cleared_due_date():
    found = check_time_limit(MAR, None, TODAY)
    assert (found.name, found.line) == ("Date missing", "Type the 3B due date")
    assert "invoice" not in found.why  # an invoice's error has the same name


def test_due_dates_at_the_edges():
    assert usual_due_date(DEC) == date(2025, 1, 20)
    assert last_day_to_claim(date(2024, 2, 29)) == date(2026, 2, 28)
