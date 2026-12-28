"""Exporting a claim: the last check, the summary, and the JSON files."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dates import today_in_india
from app.core.finding import Finding, Refused, refuse_if
from app.core.progress import Tell, tell_no_one
from app.export.inward_json import as_entry, check_against_sheet
from app.export.inward_summary import InwardSummary, summarise
from app.export.json_file import Heading, make_statements
from app.export.reversals import Reversals
from app.inward.review.listing import Filter, count_rows
from app.inward.review.recheck import recheck
from app.inward.review.store import load_sheet
from app.setup.claim_period import check_time_limit
from app.setup.claims import NotAllowed, get_draft, mark_exported, one_at_a_time
from app.setup.upload import check_claim_files
from app.storage.file_store import FileStore
from app.storage.records import NotFound, get_own
from app.storage.tables import Claim, ClaimStatus, Client, ExportedFile


def show_summary(
    session: Session, client: Client, claim_id: int, *, today: date | None = None
) -> InwardSummary:
    """A draft is checked first. One already exported is shown as it was."""
    claim = get_own(session, Claim, client.id, claim_id)
    if claim.is_earlier:
        raise NotAllowed
    if claim.status is ClaimStatus.DRAFT:
        claim = get_draft(session, client, claim_id)
        _check_once_more(session, client, claim, today or today_in_india())
    return summarise(session, claim)


def create_files(
    session: Session,
    store: FileStore,
    client: Client,
    claim_id: int,
    seen: int,
    reversals: Reversals,
    *,
    today: date | None = None,
    tell: Tell = tell_no_one,
) -> list[ExportedFile]:
    """Makes the JSON, in more than one file if it's too long, and marks the claim Exported."""
    one_at_a_time(session, client)
    claim = get_draft(session, client, claim_id)
    tell("Checking every row", 1, 3)
    _check_once_more(session, client, claim, today or today_in_india())
    summarise(session, claim)  # stops here if a difference from 2B can't be explained

    tell("Writing the JSON", 2, 3)
    sheet = [i for i in load_sheet(session, claim).values() if not i.left_out]
    heading = Heading(client.gstin, claim.first, claim.last, reversals)
    statements = make_statements(heading, map(as_entry, sheet))
    tell("Comparing it with the sheet", 3, 3)
    check_against_sheet(statements, sheet)

    for old in list_exported(session, claim):
        store.remove(session, old.stored_as)
        session.delete(old)
    files = [
        ExportedFile(
            claim_id=claim.id,
            name=_name(heading, place, len(statements)),
            stored_as=store.add(session, statement.content),
            invoices=statement.invoices,
            rows=statement.rows,
        )
        for place, statement in enumerate(statements, start=1)
    ]
    session.add_all(files)
    session.flush()
    mark_exported(session, client, claim.id, seen)
    return files


def list_exported(session: Session, claim: Claim) -> list[ExportedFile]:
    query = select(ExportedFile).where(ExportedFile.claim_id == claim.id)
    return list(session.scalars(query.order_by(ExportedFile.id)))


def read_exported(
    session: Session, store: FileStore, client: Client, claim_id: int, file_id: int
) -> tuple[str, bytes]:
    """The file's name and content. Not once the claim is opened again, as it's then out of date."""
    claim = get_own(session, Claim, client.id, claim_id)
    file = session.get(ExportedFile, file_id)
    if file is None or file.claim_id != claim.id:
        raise NotFound
    if claim.status is ClaimStatus.DRAFT:
        raise NotAllowed
    return file.name, store.read(file.stored_as)


def _check_once_more(session: Session, client: Client, claim: Claim, today: date) -> None:
    """Every rule again, on the whole claim. Nothing goes on if any of them finds something."""
    if claim.needs_filling:
        raise NotAllowed
    files = check_claim_files(session, client, claim)
    refuse_if([*files.files.values(), *files.missing.values(), *files.ticks.values()])
    due_dates = {month.month: month.due_date for month in claim.months}
    refuse_if([f for month in due_dates if (f := check_time_limit(month, due_dates, today))])

    recheck(session, client, claim, today=today)
    counts = count_rows(session, claim)
    if wrong := counts[Filter.ERRORS]:
        rows = "1 row" if wrong == 1 else f"{wrong} rows"
        raise Refused(Finding("Errors still open", f"Go back to Review and correct {rows}"))
    if not counts[Filter.READY]:
        line = "Every invoice was left out" if counts[Filter.ALL] else "The 2B has no invoices"
        raise Refused(Finding("Nothing to export", line))


def _name(heading: Heading, place: int, of: int) -> str:
    """Such as 1A_32AAAAA0001A1Z5_032025.json."""
    months = dict.fromkeys((heading.first.as_claim, heading.last.as_claim))
    part = f"_{place}of{of}" if of > 1 else ""
    return f"1A_{heading.gstin}_{'-'.join(months)}{part}.json"
