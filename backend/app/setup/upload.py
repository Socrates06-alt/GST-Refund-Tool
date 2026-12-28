"""Screen 4, Upload: taking in a claim's files, reading them, and saving what they hold."""

from dataclasses import asdict

from sqlalchemy import insert, select
from sqlalchemy.orm import Session

from app.core.dates import Month, financial_year
from app.core.file_kind import FileKind
from app.core.finding import Finding
from app.core.progress import Tell, tell_no_one
from app.core.text import clean_text
from app.readers.errors import FileError
from app.readers.gstr_2b import read_gstr_2b
from app.readers.register import read_register
from app.setup.claims import get_draft
from app.setup.upload_rules import UploadCheck, UploadedFile, check_upload
from app.storage.file_store import FileStore
from app.storage.records import NotFound
from app.storage.tables import (
    Claim,
    ClaimFile,
    Client,
    RegisterItem,
    TwoBDocument,
)


def add_file(
    session: Session,
    store: FileStore,
    client: Client,
    claim_id: int,
    kind: FileKind,
    name: str,
    content: bytes,
    tell: Tell = tell_no_one,
) -> ClaimFile:
    """Saves a file and its rows. One that can't be read is kept too, to show its error."""
    claim = get_draft(session, client, claim_id)
    claim.needs_filling = True
    file = ClaimFile(claim_id=claim.id, kind=kind, name=clean_text(name))
    file.stored_as = store.add(session, content)
    tell("Reading the file", 1, 2)
    try:
        rows = _READERS[kind](file, content)
    except FileError as error:
        file.error_name, file.error_line = error.finding.name, error.finding.line
        rows = []
    tell("Saving the rows", 2, 2)
    session.add(file)
    session.flush()
    if rows:
        table = TwoBDocument if kind is FileKind.TWO_B else RegisterItem
        session.execute(insert(table), [asdict(row) | {"file_id": file.id} for row in rows])
    return file


def remove_file(
    session: Session, store: FileStore, client: Client, claim_id: int, file_id: int
) -> None:
    """Removes a file and everything read from it. To replace one, also add the new one."""
    claim = get_draft(session, client, claim_id)
    file = session.get(ClaimFile, file_id)
    if file is None or file.claim_id != claim.id:
        raise NotFound
    store.remove(session, file.stored_as)
    session.delete(file)
    claim.needs_filling = True
    session.flush()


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


def check_claim_files(session: Session, client: Client, claim: Claim) -> UploadCheck:
    """What's left to do on the Upload screen. The client goes on once it's ready."""
    return check_upload(
        [_for_rules(session, file) for file in list_files(session, claim)],
        [month.month for month in claim.months],
        client.gstin,
        final_2b_ticked=claim.final_2b_ticked,
        register_ticked=claim.register_ticked,
    )


def _read_2b(file: ClaimFile, content: bytes) -> tuple:
    result = read_gstr_2b(content, file.name)
    file.month, file.gstin = result.month, result.gstin
    file.other_sheets = dict(result.other_sheets)
    file.amendments = [
        asdict(amendment) | {"date": amendment.date and amendment.date.isoformat()}
        for amendment in result.amendments
    ]
    file.unread = [asdict(cell) for cell in result.unread]
    return result.documents


def _read_register(file: ClaimFile, content: bytes) -> tuple:
    result = read_register(content)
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
