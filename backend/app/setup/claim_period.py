"""Which months can be claimed. Only rules here: nothing is read or saved."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date

from app.core.dates import GST_START, Month, months_between, write_months
from app.core.finding import Finding

FIRST_MONTH = Month.of(GST_START)
YEARS_ALLOWED = 2


@dataclass(frozen=True)
class Period:
    """The months of a claim already made."""

    first: Month
    last: Month
    filed: bool

    def __contains__(self, month: Month) -> bool:
        return self.first <= month <= self.last

    def __str__(self) -> str:
        return write_months(self.first, self.last)


def usual_due_date(month: Month) -> date:
    """GSTR-3B is due on the 20th of the next month, unless extended."""
    return month.next.first_day.replace(day=20)


def last_day_to_claim(due_date: date) -> date:
    year = due_date.year + YEARS_ALLOWED
    try:
        return due_date.replace(year=year)
    except ValueError:  # due on 29 February
        return date(year, 2, 28)


def why_closed(month: Month, claims: Sequence[Period], today: date) -> Finding | None:
    """Why this month can't be claimed. None if it can."""
    if finding := _outside_gst(month, today):
        return finding
    for claim in claims:
        if month in claim:
            return Finding("Already claimed", f"Remove this 2B, or check the {claim} claim")
    if any(claim.filed and month < claim.last for claim in claims):
        return Finding("Too early", "A later month is filed, so this one can't be claimed")
    return None


def check_picked_months(
    first: Month | None, last: Month | None, claims: Sequence[Period], today: date
) -> list[Finding]:
    """For the From and To of a new claim."""
    if finding := _wrong_range(first, last):
        return [finding]
    for month in months_between(first, last):
        if finding := _claimed(month, claims) or why_closed(month, claims, today):
            return [finding]
    return []


def check_earlier_claim(
    first: Month | None, last: Month | None, claims: Sequence[Period], today: date
) -> list[Finding]:
    """For months claimed before using the tool. Those can be earlier than a filed claim."""
    if finding := _wrong_range(first, last):
        return [finding]
    for month in months_between(first, last):
        if finding := _outside_gst(month, today):
            return [finding]
        if finding := _claimed(month, claims):
            return [finding]
    return []


def _claimed(month: Month, claims: Sequence[Period]) -> Finding | None:
    for claim in claims:
        if month in claim:
            why = f"{month} is already in the {claim} claim, and a month can be claimed only once."
            return Finding(
                "Already claimed", f"Pick other months, or check the {claim} claim", why=why
            )
    return None


def _wrong_range(first: Month | None, last: Month | None) -> Finding | None:
    if first is None or last is None:
        return Finding("Month missing", "Pick both months")
    if first > last:
        return Finding("Months are reversed", "The first month must come before the last")
    return None


def _outside_gst(month: Month, today: date) -> Finding | None:
    if month < FIRST_MONTH:
        return Finding("Before GST", "GST began in July 2017")
    if month > Month.of(today):
        return Finding("Future month", "This month hasn't come yet")
    return None


def check_time_limit(month: Month, due_date: date | None, today: date) -> Finding | None:
    """The finding's field is the month, as each month has its own due date."""
    if due_date is None:
        why = "The last date to claim is counted from this date."
        return Finding("Date missing", "Type the 3B due date", month.as_claim, why)
    if today > last_day_to_claim(due_date):
        line = "It's more than 2 years since the 3B due date"
        return Finding("Time barred", line, month.as_claim)
    return None
