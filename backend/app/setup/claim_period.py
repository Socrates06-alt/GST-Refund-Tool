"""Which months can be claimed. Only rules here: nothing is read or saved."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from app.core.dates import GST_START, Month, months_between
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
        return str(self.first) if self.first == self.last else f"{self.first} to {self.last}"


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
    """Why this month can't be picked. None if it can. The calendar greys it out by this."""
    if finding := _outside_gst(month, today):
        return finding
    for claim in claims:
        if month in claim:
            return Finding("Already claimed", f"{month} is in the claim for {claim}")
    if any(claim.filed and month < claim.last for claim in claims):
        return Finding("Too early", "A later month is already filed")
    return None


def check_new_claim(
    first: Month | None,
    last: Month | None,
    claims: Sequence[Period],
    due_dates: Mapping[Month, date | None],
    today: date,
) -> list[Finding]:
    """The due dates are only the ones the client changed. A blank one was cleared."""
    if finding := _wrong_range(first, last):
        return [finding]
    months = months_between(first, last)
    closed = next(filter(None, (why_closed(month, claims, today) for month in months)), None)
    if closed:
        return [closed]
    findings = (_check_time_limit(month, due_dates, today) for month in months)
    return [finding for finding in findings if finding]


def check_earlier_claim(
    first: Month | None, last: Month | None, claims: Sequence[Period], today: date
) -> list[Finding]:
    """For months claimed before using the tool. Those can be earlier than a filed claim."""
    if finding := _wrong_range(first, last):
        return [finding]
    for month in months_between(first, last):
        if finding := _outside_gst(month, today):
            return [finding]
        for claim in claims:
            if month in claim:
                return [Finding("Already claimed", f"In the claim for {claim}")]
    return []


def _wrong_range(first: Month | None, last: Month | None) -> Finding | None:
    if first is None or last is None:
        return Finding("Month missing", "Pick both months")
    if first > last:
        return Finding("Months are reversed", "From must come before To")
    return None


def _outside_gst(month: Month, today: date) -> Finding | None:
    if month < FIRST_MONTH:
        return Finding("Before GST", "It can't be before July 2017")
    if month > Month.of(today):
        return Finding("Future month", "This month hasn't come yet")
    return None


def _check_time_limit(
    month: Month, due_dates: Mapping[Month, date | None], today: date
) -> Finding | None:
    """The finding's field is the month, as each month has its own due date."""
    due_date = due_dates.get(month, usual_due_date(month))
    if due_date is None:
        return Finding("Due date missing", "Pick the 3B due date", month.as_claim)
    if today > last_day_to_claim(due_date):
        line = "More than 2 years from the 3B due date"
        return Finding("Time limit over", line, month.as_claim)
    return None
