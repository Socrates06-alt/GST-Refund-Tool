"""Claims in the client box."""

from fastapi import APIRouter
from pydantic import BaseModel

from app.setup.claims import (
    list_claims,
    mark_filed,
    next_month,
    open_again,
    remove_claim,
    remove_filed_mark,
    save_earlier_claim,
    start_claim,
)
from app.setup.upload import pick_months
from app.web.needs import Box, Store
from app.web.shapes import ClaimShape, Months, MonthText, Seen, claim_shape

router = APIRouter()


class ChangedMonths(Months, Seen):
    pass


class NextMonth(BaseModel):
    month: MonthText | None


@router.get("")
def list_all(box: Box) -> list[ClaimShape]:
    with box() as (session, client):
        return [claim_shape(claim) for claim in list_claims(session, client)]


@router.get("/next")
def show_next(box: Box) -> NextMonth:
    """The month after the latest one claimed."""
    with box() as (session, client):
        return NextMonth(month=next_month(session, client))


@router.post("", status_code=201)
def start(box: Box, months: Months | None = None) -> ClaimShape:
    """Without months, they come from the 2Bs uploaded to it."""
    with box() as (session, client):
        claim = start_claim(session, client)
        if months:
            pick_months(session, client, claim.id, months.first, months.last)
        return claim_shape(claim)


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
