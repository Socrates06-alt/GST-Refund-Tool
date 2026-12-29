"""Screen 3, New claim: taking in a claim's files, reading them, and saving what they hold."""

from collections.abc import Sequence
from dataclasses import asdict
from datetime import date

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.core.dates import Month, financial_year, months_between, today_in_india
from app.core.file_kind import FileKind
from app.core.finding import Finding, refuse_if
from app.core.progress import Tell, tell_no_one
from app.core.text import clean_text
from app.readers.errors import FileError
from app.readers.excel import Sheets, open_sheets
from app.readers.gstr_2b import read_gstr_2b
from app.readers.kind import tell_kind
from app.readers.register import read_register
from app.setup.claim_period import check_picked_months, why_closed
from app.setup.claims import get_draft, one_at_a_time, periods, set_months
from app.setup.upload_rules import (
    UploadCheck,
    UploadedFile,
    WhyClosed,
    check_upload,
    months_of,
)
from app.storage.file_store import FileStore
from app.storage.records import NotFound, get_own
from app.storage.tables import (
    Claim,
    ClaimFile,
    ClaimStatus,
    Client,
    RegisterItem,
    TwoBDocument,
)


def add_file(
    session: Session,
    store: FileStore,
    client: Client,
    claim_id: int,
    name: str,
    content: bytes,
    tell: Tell = tell_no_one,
    *,
    today: date | None = None,
) -> ClaimFile:
    """Saves a file and its rows. One that can't be read is kept too, to show its error."""
    file = ClaimFile(name=clean_text(name))
    tell("Reading the file", 1, 2)
    try:
        sheets = open_sheets(content)
        file.kind = tell_kind(sheets)
        rows = _READERS[file.kind](file, sheets)
    except FileError as error:
        file.error_name, file.error_line = error.finding.name, error.finding.line
        rows = []
    tell("Saving the rows", 2, 2)
    claim = _hold(session, client, claim_id)  # only now, as reading can take long
    file.claim_id, file.stored_as = claim.id, store.add(session, content)
    session.add(file)
    session.flush()
    if rows:
        table = TwoBDocument if file.kind is FileKind.TWO_B else RegisterItem
        session.execute(insert(table), [asdict(row) | {"file_id": file.id} for row in rows])
    _files_changed(session, client, claim, today)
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
    store.remove(session, file.stored_as)
    session.delete(file)
    session.flush()
    _files_changed(session, client, claim, today)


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


def _files_changed(session: Session, client: Client, claim: Claim, today: date | None) -> None:
    claim.needs_filling = True
    set_months(session, claim, _months_of(session, client, claim, today or today_in_india()))
    session.flush()


def _months_of(session: Session, client: Client, claim: Claim, today: date) -> list[Month]:
    before = [month.month for month in claim.months]
    if claim.months_picked:
        return before
    two_bs = [
        UploadedFile(id=file.id, kind=file.kind, month=file.month, gstin=file.gstin or "")
        for file in list_files(session, claim)
        if not file.error_name
    ]
    return months_of(two_bs, client.gstin, before, _why_closed(session, client, claim, today))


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


def list_documents(session: Session, claim: Claim) -> list[tuple[TwoBDocument, Month]]:
    """Every row of the claim's 2Bs with its month, in the order of 1A.

    The order doesn't depend on which file was uploaded first.
    """
    table = TwoBDocument
    query = (
        select(table, ClaimFile.month)
        .join(ClaimFile, ClaimFile.id == table.file_id)
        .where(ClaimFile.claim_id == claim.id)
        .order_by(ClaimFile.month, table.sheet, table.row, table.gstin, table.number)
    )
    return [(document, month) for document, month in session.execute(query)]


def list_register_items(session: Session, claim: Claim) -> list[RegisterItem]:
    """Every item of the claim's registers, in an order that doesn't depend on the uploads."""
    query = (
        select(RegisterItem)
        .join(ClaimFile, ClaimFile.id == RegisterItem.file_id)
        .where(ClaimFile.claim_id == claim.id)
        .order_by(ClaimFile.fingerprint, RegisterItem.row)
    )
    return list(session.scalars(query))


def list_files(session: Session, claim: Claim) -> list[ClaimFile]:
    """In the order they were uploaded."""
    query = select(ClaimFile).where(ClaimFile.claim_id == claim.id).order_by(ClaimFile.id)
    return list(session.scalars(query))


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


def _read_2b(file: ClaimFile, sheets: Sheets) -> Sequence:
    result = read_gstr_2b(sheets, file.name)
    file.month, file.gstin = result.month, result.gstin
    file.other_sheets = dict(result.other_sheets)
    file.amendments = [
        asdict(amendment) | {"date": amendment.date and amendment.date.isoformat()}
        for amendment in result.amendments
    ]
    file.unread = [asdict(cell) for cell in result.unread]
    return result.documents


def _read_register(file: ClaimFile, sheets: Sheets) -> Sequence:
    result = read_register(sheets)
    file.fingerprint = result.fingerprint
    file.unread = [asdict(cell) for cell in result.unread]
    return result.items


_READERS = {FileKind.TWO_B: _read_2b, FileKind.REGISTER: _read_register}


def _for_rules(session: Session, file: ClaimFile) -> UploadedFile:
    rows = session.execute(
        select(TwoBDocument.type, TwoBDocument.gstin, TwoBDocument.number, TwoBDocument.date).where(
            TwoBDocument.file_id == file.id
        )
    ).all()
    return UploadedFile(
        id=file.id,
        kind=file.kind,
        error=Finding(file.error_name, file.error_line) if file.error_name else None,
        month=file.month,
        gstin=file.gstin or "",
        latest_date=max((row.date for row in rows if row.date), default=None),
        documents=frozenset(
            (row.type, row.gstin, row.number.upper(), financial_year(row.date))
            for row in rows
            if row.number and row.date
        ),
        fingerprint=file.fingerprint or "",
    )
