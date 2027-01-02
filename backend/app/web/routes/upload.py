"""Screen 3, New claim. Files are read, and 1A is filled, in the background."""

from datetime import date, datetime
from typing import Annotated

from fastapi import APIRouter, Form, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.dates import Month
from app.core.file_kind import REGISTERS, FileKind
from app.core.finding import Finding
from app.export.with_3b import MonthCheck, compare_files
from app.setup.claim_period import last_day_to_claim, usual_due_date
from app.setup.claims import set_due_date
from app.setup.upload import (
    check_claim_files,
    list_files,
    open_files,
    pick_months,
    remove_file,
    set_ticks,
    where_shown,
)
from app.setup.upload_rules import needs_final_tick
from app.storage.tables import Claim, ClaimFile, Client, JobKind
from app.web.answers import Error
from app.web.jobs import add_job, get_job
from app.web.needs import Box, Store, read_upload
from app.web.shapes import ClaimShape, JobShape, Months, MonthText, Shape, as_error, claim_shape

router = APIRouter()


class FileShape(Shape):
    id: int
    kind: FileKind | None
    name: str
    month: MonthText | None
    place: FileKind | None  # where it's shown
    place_month: MonthText | None
    uploaded_at: datetime
    error: Error | None = None


class DueDate(BaseModel):
    month: MonthText
    due_date: date | None = None  # of 3B


class MonthShape(DueDate):
    last_day: date | None  # to claim. None if the due date is blank
    missing: Error | None  # if it has no 2B
    gstr_1_missing: Error | None
    due_changed: bool  # by the client, as it was extended
    error: Error | None  # in its due date


class Tick(BaseModel):
    shown: bool
    ticked: bool
    error: Error | None


class UploadShape(BaseModel):
    """Everything on the screen. The client goes on once it's ready."""

    claim: ClaimShape
    files: list[FileShape]
    months: list[MonthShape]
    final_2b: Tick
    registers_are_for_client: Tick
    with_3b: list[MonthCheck]
    ready: bool


class Ticks(BaseModel):
    final_2b: bool
    registers_are_for_client: bool


def _file_shape(file: ClaimFile, months: list[Month], error: Finding | None) -> FileShape:
    place, place_month = where_shown(file, months, wrong=error is not None)
    changed = {"place": place, "place_month": place_month, "error": as_error(error)}
    return FileShape.model_validate(file).model_copy(update=changed)


def _screen(session: Session, client: Client, claim: Claim) -> UploadShape:
    files = list_files(session, claim)
    check = check_claim_files(session, client, claim)
    return UploadShape(
        claim=claim_shape(claim),
        files=[
            _file_shape(file, [month.month for month in claim.months], check.files.get(file.id))
            for file in files
        ],
        months=[
            MonthShape(
                month=month.month,
                due_date=month.due_date,
                last_day=month.due_date and last_day_to_claim(month.due_date),
                due_changed=month.due_date != usual_due_date(month.month),
                missing=as_error(check.missing.get((FileKind.TWO_B, month.month))),
                gstr_1_missing=as_error(check.missing.get((FileKind.GSTR_1, month.month))),
                error=as_error(check.due_dates.get(month.month)),
            )
            for month in claim.months
        ],
        final_2b=Tick(
            shown=any(file.kind is FileKind.TWO_B for file in files)
            and needs_final_tick([month.month for month in claim.months]),
            ticked=claim.final_2b_ticked,
            error=as_error(check.ticks.get(FileKind.TWO_B)),
        ),
        registers_are_for_client=Tick(
            shown=any(file.kind in REGISTERS for file in files),
            ticked=claim.register_ticked,
            error=as_error(check.ticks.get(FileKind.REGISTER)),
        ),
        with_3b=compare_files(session, claim, files, check.files),
        ready=check.ready,
    )


@router.get("/files")
def show(box: Box, claim_id: int) -> UploadShape:
    with box() as (session, client):
        return _screen(session, client, open_files(session, client, claim_id))


@router.post("/files", status_code=202)
def upload(
    box: Box,
    store: Store,
    claim_id: int,
    file: UploadFile,
    instead_of: Annotated[int | None, Form()] = None,
    place: Annotated[FileKind | None, Form()] = None,
    place_month: Annotated[MonthText | None, Form()] = None,
) -> JobShape:
    """Adds a file, in place of another if it's a replacement.

    The place is where on the screen it was uploaded, if it was in one, and its month.
    """
    content = read_upload(file)
    details = {
        "name": file.filename or "",
        "instead_of": instead_of,
        "place": place,
        "place_month": place_month and place_month.as_claim,
    }
    with box() as (session, client):
        key = store.add(session, content)
        return JobShape.of_job(add_job(session, client, claim_id, JobKind.UPLOAD, details, key))


@router.delete("/files/{file_id}")
def remove(box: Box, store: Store, claim_id: int, file_id: int) -> UploadShape:
    with box() as (session, client):
        remove_file(session, store, client, claim_id, file_id)
        return _screen(session, client, open_files(session, client, claim_id))


@router.put("/ticks")
def tick(box: Box, claim_id: int, ticks: Ticks) -> UploadShape:
    with box() as (session, client):
        claim = set_ticks(
            session,
            client,
            claim_id,
            final_2b=ticks.final_2b,
            register=ticks.registers_are_for_client,
        )
        return _screen(session, client, claim)


@router.put("/months")
def change_months(box: Box, claim_id: int, months: Months) -> UploadShape:
    with box() as (session, client):
        claim = pick_months(session, client, claim_id, months.first, months.last)
        return _screen(session, client, claim)


@router.put("/due-date")
def change_due_date(box: Box, claim_id: int, new: DueDate) -> UploadShape:
    """For a month whose 3B due date was extended."""
    with box() as (session, client):
        return _screen(
            session, client, set_due_date(session, client, claim_id, new.month, new.due_date)
        )


@router.post("/fill", status_code=202)
def fill(box: Box, claim_id: int) -> JobShape:
    with box() as (session, client):
        return JobShape.of_job(add_job(session, client, claim_id, JobKind.FILL))


@router.get("/jobs/{job_id}")
def progress(box: Box, claim_id: int, job_id: int) -> JobShape:
    with box() as (session, client):
        return JobShape.of_job(get_job(session, client, claim_id, job_id))
