"""Claims in the client box, and Screen 3, New claim."""

from datetime import date

from fastapi import APIRouter
from pydantic import BaseModel

from app.core.dates import Month, months_between, today_in_india
from app.setup.claim_period import (
    FIRST_MONTH,
    check_time_limit,
    last_day_to_claim,
    usual_due_date,
    why_closed,
)
from app.setup.claims import (
    list_claims,
    mark_filed,
    open_again,
    periods,
    remove_claim,
    remove_filed_mark,
    save_earlier_claim,
    start_claim,
)
from app.web.answers import Error
from app.web.needs import Box, Store
from app.web.shapes import ClaimShape, MonthText, Seen, as_error, claim_shape

router = APIRouter()


class Months(BaseModel):
    first: MonthText | None = None
    last: MonthText | None = None


class ChangedMonths(Months, Seen):
    pass


class NewClaim(Months):
    due_dates: dict[MonthText, date | None] = {}  # only the ones the client changed


class CalendarMonth(BaseModel):
    month: MonthText
    name: str
    closed: Error | None  # why it can't be picked
    due_date: date  # of 3B, if it wasn't extended


class DueDate(BaseModel):
    month: MonthText
    due_date: date | None = None


class TimeLimit(BaseModel):
    last_day: date | None  # to claim. None if the due date is blank
    error: Error | None


@router.get("")
def list_all(box: Box) -> list[ClaimShape]:
    with box() as (session, client):
        return [claim_shape(claim) for claim in list_claims(session, client)]


@router.get("/calendar")
def calendar(box: Box) -> list[CalendarMonth]:
    """Every month of every financial year, from the one GST began in to this one."""
    today = today_in_india()
    with box() as (session, client):
        claimed = periods(session, client)
    return [
        CalendarMonth(
            month=month,
            name=str(month),
            closed=as_error(why_closed(month, claimed, today)),
            due_date=usual_due_date(month),
        )
        for month in months_between(_year_start(FIRST_MONTH), _year_end(Month.of(today)))
    ]


def _year_start(month: Month) -> Month:
    return Month(month.year if month.month >= 4 else month.year - 1, 4)


def _year_end(month: Month) -> Month:
    return Month(_year_start(month).year + 1, 3)


@router.post("/time-limit")
def time_limit(box: Box, picked: DueDate) -> TimeLimit:
    """While the client picks: the last day to claim a month, with this 3B due date."""
    month, due_date = picked.month, picked.due_date
    with box():
        return TimeLimit(
            last_day=due_date and last_day_to_claim(due_date),
            error=as_error(check_time_limit(month, {month: due_date}, today_in_india())),
        )


@router.post("", status_code=201)
def start(box: Box, new: NewClaim) -> ClaimShape:
    with box() as (session, client):
        return claim_shape(start_claim(session, client, new.first, new.last, new.due_dates))


@router.post("/earlier", status_code=201)
def add_earlier(box: Box, months: Months) -> ClaimShape:
    """A claim made before using the tool."""
    with box() as (session, client):
        return claim_shape(save_earlier_claim(session, client, months.first, months.last))


@router.put("/earlier/{claim_id}")
def change_earlier(box: Box, claim_id: int, months: ChangedMonths) -> ClaimShape:
    with box() as (session, client):
        change = (claim_id, months.seen)
        claim = save_earlier_claim(session, client, months.first, months.last, change=change)
        return claim_shape(claim)


@router.delete("/{claim_id}", status_code=204)
def remove(box: Box, store: Store, claim_id: int, seen: int) -> None:
    with box() as (session, client):
        remove_claim(session, store, client, claim_id, seen)


@router.post("/{claim_id}/open-again")
def open_exported(box: Box, claim_id: int, claim: Seen) -> ClaimShape:
    with box() as (session, client):
        return claim_shape(open_again(session, client, claim_id, claim.seen))


@router.post("/{claim_id}/filed")
def file(box: Box, claim_id: int, claim: Seen) -> ClaimShape:
    with box() as (session, client):
        return claim_shape(mark_filed(session, client, claim_id, claim.seen))


@router.post("/{claim_id}/not-filed")
def unfile(box: Box, claim_id: int, claim: Seen) -> ClaimShape:
    with box() as (session, client):
        return claim_shape(remove_filed_mark(session, client, claim_id, claim.seen))
