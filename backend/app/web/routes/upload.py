"""Screen 4, Upload. Files are read, and 1A is filled, in the background."""

from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Form, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.file_kind import FileKind
from app.setup.upload import check_claim_files, list_files, remove_file, set_ticks
from app.setup.upload_rules import needs_final_tick
from app.storage.records import get_own
from app.storage.tables import Claim, Client, JobKind
from app.web.answers import Error
from app.web.jobs import add_job, get_job
from app.web.needs import Box, Store, read_upload
from app.web.shapes import ClaimShape, JobShape, MonthText, Shape, as_error, claim_shape

router = APIRouter()


class FileShape(Shape):
    id: int
    kind: FileKind
    name: str
    month: MonthText | None
    uploaded_at: datetime
    error: Error | None = None


class MissingMonth(BaseModel):
    month: MonthText
    error: Error


class Tick(BaseModel):
    shown: bool
    ticked: bool
    error: Error | None


class UploadShape(BaseModel):
    """Everything on the screen. The client goes on once it's ready."""

    claim: ClaimShape
    files: list[FileShape]
    missing: list[MissingMonth]
    final_2b: Tick
    register_is_for_client: Tick
    ready: bool


class Ticks(BaseModel):
    final_2b: bool
    register_is_for_client: bool


def _screen(session: Session, client: Client, claim: Claim) -> UploadShape:
    files = list_files(session, claim)
    check = check_claim_files(session, client, claim)
    return UploadShape(
        claim=claim_shape(claim),
        files=[
            FileShape.model_validate(file).model_copy(
                update={"error": as_error(check.files.get(file.id))}
            )
            for file in files
        ],
        missing=[
            MissingMonth(month=month, error=as_error(finding))
            for month, finding in check.missing.items()
        ],
        final_2b=Tick(
            shown=needs_final_tick([month.month for month in claim.months]),
            ticked=claim.final_2b_ticked,
            error=as_error(check.ticks.get(FileKind.TWO_B)),
        ),
        register_is_for_client=Tick(
            shown=any(file.kind is FileKind.REGISTER for file in files),
            ticked=claim.register_ticked,
            error=as_error(check.ticks.get(FileKind.REGISTER)),
        ),
        ready=check.ready,
    )


@router.get("/files")
def show(box: Box, claim_id: int) -> UploadShape:
    with box() as (session, client):
        return _screen(session, client, get_own(session, Claim, client.id, claim_id))


@router.post("/files", status_code=202)
def upload(
    box: Box,
    store: Store,
    claim_id: int,
    kind: Annotated[FileKind, Form()],
    file: UploadFile,
    instead_of: Annotated[int | None, Form()] = None,
) -> JobShape:
    """Adds one file, in place of another if it's a replacement."""
    content = read_upload(file)
    details = {"kind": kind, "name": file.filename or "", "instead_of": instead_of}
    with box() as (session, client):
        key = store.add(session, content)
        return JobShape.of_job(add_job(session, client, claim_id, JobKind.UPLOAD, details, key))


@router.delete("/files/{file_id}")
def remove(box: Box, store: Store, claim_id: int, file_id: int) -> UploadShape:
    with box() as (session, client):
        remove_file(session, store, client, claim_id, file_id)
        return _screen(session, client, get_own(session, Claim, client.id, claim_id))


@router.put("/ticks")
def tick(box: Box, claim_id: int, ticks: Ticks) -> UploadShape:
    with box() as (session, client):
        claim = set_ticks(
            session,
            client,
            claim_id,
            final_2b=ticks.final_2b,
            register=ticks.register_is_for_client,
        )
        return _screen(session, client, claim)


@router.post("/fill", status_code=202)
def fill(box: Box, claim_id: int) -> JobShape:
    with box() as (session, client):
        return JobShape.of_job(add_job(session, client, claim_id, JobKind.FILL))


@router.get("/jobs/{job_id}")
def progress(box: Box, claim_id: int, job_id: int) -> JobShape:
    with box() as (session, client):
        return JobShape.of_job(get_job(session, client, claim_id, job_id))
