"""Screen 3, New claim: taking in a claim's files, reading them, and saving what they hold."""

from collections.abc import Collection
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dates import Month, months_between, today_in_india
from app.core.file_kind import REGISTERS, FileKind
from app.core.finding import Finding, Refused, refuse_if
from app.core.progress import Tell, tell_no_one
from app.core.text import clean_text
from app.readers.errors import FileError
from app.setup.claim_period import check_picked_months, why_closed
from app.setup.claims import get_draft, one_at_a_time, periods, set_months
from app.setup.upload_rules import (
    UploadCheck,
    UploadedFile,
    WhyClosed,
    check_upload,
    months_of,
)
from app.setup.uploaded_rows import documents_in, read_file, save_rows
from app.storage.file_store import FileStore
from app.storage.records import NotFound, get_own
from app.storage.tables import Claim, ClaimFile, ClaimStatus, Client


def add_file(
    session: Session,
    store: FileStore,
    client: Client,
    claim_id: int,
    name: str,
    content: bytes,
    tell: Tell = tell_no_one,
    *,
    place: FileKind | None = None,
    place_month: Month | None = None,
    today: date | None = None,
) -> ClaimFile:
    """Saves a file and its rows. One that can't be read is kept too, to show its error there.

    The place is where the client uploaded it. What's inside the file decides first. If neither
    says where it goes, it's refused.
    """
    file = ClaimFile(name=clean_text(name), place=place, place_month=place_month)
    tell("Reading the file", 1, 2)
    try:
        rows = read_file(file, content, place)
    except FileError as error:
        if place is None and file.kind not in REGISTERS:
            raise Refused(Finding(f"{file.name} not added", error.finding.line)) from None
        file.error_name, file.error_line = error.finding.name, error.finding.line
        rows = {}
    tell("Saving the rows", 2, 2)
    claim = _hold(session, client, claim_id)  # only now, as reading can take long
    file.claim_id, file.stored_as = claim.id, store.add(session, content)
    session.add(file)
    session.flush()
    save_rows(session, file, rows)
    _files_changed(session, client, claim, today, file.kind)
    return file


def remove_file(
    session: Session,
    store: FileStore,
    client: Client,
    claim_id: int,
    file_id: int,
    *,
    today: date | None = None,
) -> None:
    """Removes a file and everything read from it. To replace one, also add the new one."""
    claim = _hold(session, client, claim_id)
    file = session.get(ClaimFile, file_id)
    if file is None or file.claim_id != claim.id:
        raise NotFound
    kind = file.kind
    store.remove(session, file.stored_as)
    session.delete(file)
    session.flush()
    _files_changed(session, client, claim, today, kind)


def pick_months(
    session: Session,
    client: Client,
    claim_id: int,
    first: Month | None,
    last: Month | None,
    *,
    today: date | None = None,
) -> Claim:
    """From and To, as the client picked them. They stay, whatever is uploaded after."""
    claim = _hold(session, client, claim_id)
    others = periods(session, client, without=claim)
    refuse_if(check_picked_months(first, last, others, today or today_in_india()))
    claim.months_picked = claim.needs_filling = True
    set_months(session, claim, months_between(first, last))
    session.flush()
    return claim


def open_files(
    session: Session, client: Client, claim_id: int, *, today: date | None = None
) -> Claim:
    """The claim, for its screen. A month another claim has let go of since is taken in."""
    claim = get_own(session, Claim, client.id, claim_id)
    if claim.status is not ClaimStatus.DRAFT or claim.is_earlier:
        return claim
    today = today or today_in_india()
    if _months_of(session, client, claim, today) != [month.month for month in claim.months]:
        claim = _hold(session, client, claim_id)
        _files_changed(session, client, claim, today)
    return claim


def _hold(session: Session, client: Client, claim_id: int) -> Claim:
    """The client's other claims are held off too, as the months may change."""
    one_at_a_time(session, client)
    return get_draft(session, client, claim_id)


def _files_changed(
    session: Session,
    client: Client,
    claim: Claim,
    today: date | None,
    kind: FileKind | None = None,
) -> None:
    """A 3B is only compared, so 1A stays as it is unless the months change."""
    before = [month.month for month in claim.months]
    months = _months_of(session, client, claim, today or today_in_india())
    if kind is not FileKind.GSTR_3B or months != before:
        claim.needs_filling = True
    set_months(session, claim, months)
    session.flush()


def _months_of(session: Session, client: Client, claim: Claim, today: date) -> list[Month]:
    before = [month.month for month in claim.months]
    if claim.months_picked:
        return before
    usable = [
        UploadedFile(id=file.id, kind=file.kind, month=file.month, gstin=file.gstin or "")
        for file in list_files(session, claim)
        if not file.error_name
    ]
    return months_of(usable, client.gstin, before, _why_closed(session, client, claim, today))


def _why_closed(session: Session, client: Client, claim: Claim, today: date) -> WhyClosed:
    """A month already in this claim stays open to it."""
    own = {month.month for month in claim.months}
    others = periods(session, client, without=claim)
    return lambda month: None if month in own else why_closed(month, others, today)


def set_ticks(
    session: Session, client: Client, claim_id: int, *, final_2b: bool, register: bool
) -> Claim:
    claim = get_draft(session, client, claim_id)
    claim.final_2b_ticked, claim.register_ticked = final_2b, register
    session.flush()
    return claim


def list_files(session: Session, claim: Claim) -> list[ClaimFile]:
    """In the order they were uploaded."""
    query = select(ClaimFile).where(ClaimFile.claim_id == claim.id).order_by(ClaimFile.id)
    return list(session.scalars(query))


def where_shown(
    file: ClaimFile, months: Collection[Month], *, wrong: bool
) -> tuple[FileKind | None, Month | None]:
    """The kind and the month of its place. With an error, it stays where it was uploaded."""
    if not wrong or file.place is None:
        return file.kind, file.month
    if file.place in REGISTERS or file.place_month:
        return file.place, file.place_month
    return file.place, file.month if file.month in months else None


def check_claim_files(
    session: Session, client: Client, claim: Claim, *, today: date | None = None
) -> UploadCheck:
    """What's left to do on the New claim screen. The client goes on once it's ready."""
    today = today or today_in_india()
    return check_upload(
        [_for_rules(session, file) for file in list_files(session, claim)],
        {month.month: month.due_date for month in claim.months},
        client.gstin,
        _why_closed(session, client, claim, today),
        today,
        months_picked=claim.months_picked,
        final_2b_ticked=claim.final_2b_ticked,
        register_ticked=claim.register_ticked,
    )


def _for_rules(session: Session, file: ClaimFile) -> UploadedFile:
    found = documents_in(session, file)
    return UploadedFile(
        id=file.id,
        kind=file.kind,
        error=Finding(file.error_name, file.error_line) if file.error_name else None,
        month=file.month,
        gstin=file.gstin or "",
        latest_date=found.latest_date,
        documents=found.documents,
        fingerprint=file.fingerprint or "",
    )
