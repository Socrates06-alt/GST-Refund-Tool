"""Claims: starting one, entering earlier ones, and moving between Draft, Exported and Filed."""

from collections.abc import Sequence
from datetime import UTC, date, datetime

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.dates import Month, months_between, today_in_india
from app.core.finding import refuse_if
from app.setup.claim_period import Period, check_earlier_claim, usual_due_date
from app.storage.file_store import FileStore
from app.storage.records import NotFound, check_version, get_own
from app.storage.tables import Claim, ClaimFile, ClaimMonth, ClaimStatus, Client, ExportedFile, Job

_NOT_KNOWN = Month(9999, 12)  # puts a claim without months first


class NotAllowed(Exception):
    """The claim's status doesn't allow this. The screens don't offer it, so it has no wording."""


def list_claims(session: Session, client: Client) -> list[Claim]:
    """The latest months first, after any that have none yet."""
    claims = session.scalars(select(Claim).where(Claim.client_id == client.id))
    return sorted(claims, key=lambda claim: claim.last or _NOT_KNOWN, reverse=True)


def periods(session: Session, client: Client, *, without: Claim | None = None) -> list[Period]:
    return [
        Period(claim.first, claim.last, claim.status is ClaimStatus.FILED)
        for claim in list_claims(session, client)
        if claim is not without and claim.months
    ]


def next_month(session: Session, client: Client, *, today: date | None = None) -> Month | None:
    """The month after the latest one claimed, once it has come."""
    claimed = periods(session, client)
    if not claimed:
        return None
    month = max(claim.last for claim in claimed).next
    return month if month <= Month.of(today or today_in_india()) else None


def start_claim(session: Session, client: Client) -> Claim:
    """It has no months yet. The client picks them, or they come from its 2Bs."""
    claim = Claim(client_id=client.id, status=ClaimStatus.DRAFT, months=[])
    session.add(claim)
    session.flush()
    return claim


def set_months(session: Session, claim: Claim, months: Sequence[Month]) -> None:
    """Months that stay keep their due dates. Hold off the client's other claims before this."""
    before = {month.month: month for month in claim.months}
    if list(before) == list(months):
        return
    claim.months = [
        before.get(month)
        or ClaimMonth(client_id=claim.client_id, month=month, due_date=usual_due_date(month))
        for month in months
    ]
    session.flush()


def set_due_date(
    session: Session, client: Client, claim_id: int, month: Month, due_date: date | None
) -> Claim:
    claim = get_draft(session, client, claim_id)
    found = next((one for one in claim.months if one.month == month), None)
    if found is None:
        raise NotFound
    found.due_date = due_date
    session.flush()
    return claim


def save_earlier_claim(
    session: Session,
    client: Client,
    first: Month | None,
    last: Month | None,
    *,
    change: tuple[int, int] | None = None,
    today: date | None = None,
) -> Claim:
    """Adds a claim made before using the tool, or changes one.

    It counts as filed. A change needs the claim's id and the version seen.
    """
    one_at_a_time(session, client)
    if change:
        claim = _get(session, client, *change)
        _require(claim.is_earlier)
    else:
        claim = Claim(client_id=client.id, status=ClaimStatus.FILED, is_earlier=True)
    others = periods(session, client, without=claim)
    refuse_if(check_earlier_claim(first, last, others, today or today_in_india()))
    if change:
        claim.months = []
        session.flush()  # the old months must go first, as some may be entered again
        claim.changed_at = datetime.now(UTC)  # so the version goes up
    claim.months = [
        ClaimMonth(client_id=client.id, month=month) for month in months_between(first, last)
    ]
    session.add(claim)
    session.flush()
    return claim


def remove_claim(
    session: Session, store: FileStore, client: Client, claim_id: int, seen: int
) -> None:
    """Removes a draft with its files, or an earlier claim entered by mistake."""
    claim = _get(session, client, claim_id, seen)
    _require(claim.status is ClaimStatus.DRAFT or claim.is_earlier)
    _remove(session, store, [claim.id])


def remove_all_claims(session: Session, store: FileStore, client: Client) -> None:
    """Whatever their status, with their files. Only when the client goes too."""
    one_at_a_time(session, client)
    mine = select(Claim.id).where(Claim.client_id == client.id).order_by(Claim.id)
    _remove(session, store, session.scalars(mine.with_for_update()).all())


def _remove(session: Session, store: FileStore, ids: Sequence[int]) -> None:
    for table in (ClaimFile, ExportedFile, Job):
        for key in session.scalars(select(table.stored_as).where(table.claim_id.in_(ids))):
            if key:
                store.remove(session, key)
    session.execute(delete(Claim).where(Claim.id.in_(ids)))


def mark_exported(session: Session, client: Client, claim_id: int, seen: int) -> Claim:
    """Used by the export, once it has created the JSON."""
    return _move(session, client, claim_id, seen, ClaimStatus.DRAFT, ClaimStatus.EXPORTED)


def open_again(session: Session, client: Client, claim_id: int, seen: int) -> Claim:
    return _move(session, client, claim_id, seen, ClaimStatus.EXPORTED, ClaimStatus.DRAFT)


def mark_filed(session: Session, client: Client, claim_id: int, seen: int) -> Claim:
    return _move(session, client, claim_id, seen, ClaimStatus.EXPORTED, ClaimStatus.FILED)


def remove_filed_mark(session: Session, client: Client, claim_id: int, seen: int) -> Claim:
    return _move(session, client, claim_id, seen, ClaimStatus.FILED, ClaimStatus.EXPORTED)


def get_draft(session: Session, client: Client, claim_id: int) -> Claim:
    """A claim to work on, held until this action is saved. Exported and filed ones are locked."""
    claim = get_own(session, Claim, client.id, claim_id, lock=True)
    _require(claim.status is ClaimStatus.DRAFT)
    return claim


def _move(
    session: Session, client: Client, claim_id: int, seen: int, old: ClaimStatus, new: ClaimStatus
) -> Claim:
    claim = _get(session, client, claim_id, seen)
    _require(claim.status is old and not claim.is_earlier)
    claim.status = new
    session.flush()
    return claim


def _get(session: Session, client: Client, claim_id: int, seen: int) -> Claim:
    one_at_a_time(session, client)
    claim = get_own(session, Claim, client.id, claim_id, lock=True)
    check_version(claim, seen)
    return claim


def _require(allowed: bool) -> None:
    if not allowed:
        raise NotAllowed


def one_at_a_time(session: Session, client: Client) -> None:
    """Holds off other changes to this client's claims, so two can't take the same month at once."""
    found = session.scalar(select(Client.id).where(Client.id == client.id).with_for_update())
    if found is None:
        raise NotFound
