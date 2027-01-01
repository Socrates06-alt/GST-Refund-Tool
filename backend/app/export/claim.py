"""Exporting a claim: the last check, the summary, and the JSON files."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dates import today_in_india
from app.core.finding import Finding, Refused, refuse_if
from app.core.progress import Tell, tell_no_one
from app.export.hsn_check import HsnLine, check_hsns
from app.export.inward_json import INWARD_JSON, as_entry
from app.export.inward_summary import InwardSummary
from app.export.inward_summary import summarise as summarise_inward
from app.export.json_file import Heading, check_against_sheet, make_statements
from app.export.outward_json import OUTWARD_JSON
from app.export.outward_json import as_entry as as_outward_entry
from app.export.outward_summary import OutwardSummary
from app.export.outward_summary import summarise as summarise_outward
from app.export.reversals import Reversals
from app.export.with_3b import MonthCheck, compare_1a, compare_files, reversals_of
from app.inward.review.side import INWARD
from app.outward.review.side import OUTWARD
from app.review.listing import Filter, count_rows
from app.review.store import load_sheet
from app.setup.claims import NotAllowed, get_draft, mark_exported, one_at_a_time
from app.setup.upload import check_claim_files, list_files
from app.storage.file_store import FileStore
from app.storage.records import NotFound, get_own
from app.storage.tables import Claim, ClaimStatus, Client, ExportedFile


@dataclass(frozen=True)
class ToCorrect:
    """How many rows of each side have an error."""

    inward: int = 0
    outward: int = 0


@dataclass(frozen=True)
class Summary:
    """A side with an error has no totals yet, and until both are right 3B is beside the files."""

    to_correct: ToCorrect
    inward: InwardSummary | None
    outward: OutwardSummary | None
    with_3b: list[MonthCheck]
    hsns: list[HsnLine]  # 1A beside GSTR-1's HSN summary. None if it has no summary
    reversals: dict[str, str] | None  # by field. None if a month has no 3B


@dataclass(frozen=True)
class _Words:
    """What to say if a side has nothing to export."""

    left_out: str
    empty: str


_SIDES = (
    (INWARD, _Words("Every inward invoice was left out", "The 2B has no invoices")),
    (OUTWARD, _Words("Every outward invoice was left out", "GSTR-1 has no invoices")),
)


def show_summary(
    session: Session, client: Client, claim_id: int, *, today: date | None = None
) -> Summary:
    """A draft is checked first. One already exported is shown as it was."""
    claim = get_own(session, Claim, client.id, claim_id)
    if claim.is_earlier:
        raise NotAllowed
    wrong = ToCorrect()
    if claim.status is ClaimStatus.DRAFT:
        claim = get_draft(session, client, claim_id)
        wrong = _check_once_more(session, client, claim, today or today_in_india())
    files = list_files(session, claim)
    return Summary(
        wrong,
        None if wrong.inward else summarise_inward(session, claim),
        None if wrong.outward else summarise_outward(session, claim),
        compare_1a(session, claim, files)
        if wrong == ToCorrect()
        else compare_files(session, claim, files, ()),
        check_hsns(session, claim, files),
        reversals_of(claim, files),
    )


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
    wrong = _check_once_more(session, client, claim, today or today_in_india())
    if count := wrong.inward + wrong.outward:
        rows = "1 row" if count == 1 else f"{count} rows"
        raise Refused(Finding("Errors still open", f"Correct {rows} in Review"))
    for summarise in (summarise_inward, summarise_outward):
        summarise(session, claim)  # stops here if a difference can't be explained

    tell("Writing the JSON", 2, 3)
    inward, outward = (load_sheet(session, side.tables, claim).values() for side, _ in _SIDES)
    inward = [invoice for invoice in inward if not invoice.left_out]
    outward = [invoice for invoice in outward if invoice.used_rows]
    heading = Heading(client.gstin, claim.first, claim.last, reversals)
    statements = make_statements(heading, [*map(as_entry, inward), *map(as_outward_entry, outward)])
    tell("Comparing it with the sheet", 3, 3)
    check_against_sheet(statements, INWARD_JSON, [(i.document_type, i.rows) for i in inward])
    check_against_sheet(statements, OUTWARD_JSON, [(i.document_type, i.used_rows) for i in outward])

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


def _check_once_more(session: Session, client: Client, claim: Claim, today: date) -> ToCorrect:
    """Every rule again, on the whole claim. Only the rows with an error are left to the caller."""
    if claim.needs_filling:
        raise NotAllowed
    refuse_if(check_claim_files(session, client, claim, today=today).findings)

    counts = []
    for side, _ in _SIDES:
        side.recheck(session, client, claim, None, today=today)
        counts.append(count_rows(session, side, claim))
    refuse_if(
        [
            Finding("Nothing to export", words.left_out if each[Filter.ALL] else words.empty)
            for (_, words), each in zip(_SIDES, counts, strict=True)
            if not each[Filter.READY] and not each[Filter.ERRORS]
        ]
    )
    return ToCorrect(*(each[Filter.ERRORS] for each in counts))


def _name(heading: Heading, place: int, of: int) -> str:
    """Such as 1A_32AAAAA0001A1Z5_032025.json."""
    months = dict.fromkeys((heading.first.as_claim, heading.last.as_claim))
    part = f"_{place}of{of}" if of > 1 else ""
    return f"1A_{heading.gstin}_{'-'.join(months)}{part}.json"
