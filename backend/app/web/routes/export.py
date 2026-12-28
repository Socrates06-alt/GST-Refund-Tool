"""Screen 6, Export. The JSON is made in the background."""

from datetime import datetime

from fastapi import APIRouter, Response
from pydantic import Field

from app.export.claim import list_exported, read_exported, show_summary
from app.export.inward_summary import InwardSummary
from app.export.reversals import read_reversals
from app.storage.records import get_own
from app.storage.tables import Claim, ClaimStatus, JobKind
from app.web.jobs import add_job
from app.web.needs import Box, Store
from app.web.shapes import JobShape, Seen, Shape

router = APIRouter()


class Create(Seen):
    reversals: dict[str, str] = Field({})  # such as "rvslCGST.tolIGST". From 3B later


class ExportedShape(Shape):
    id: int
    name: str
    invoices: int
    rows: int
    made_at: datetime


@router.get("/summary")
def summary(box: Box, claim_id: int) -> InwardSummary:
    """The last check comes first, so this can also give "Errors still open"."""
    with box() as (session, client):
        return show_summary(session, client, claim_id)


@router.post("/files", status_code=202)
def create(box: Box, claim_id: int, wanted: Create) -> JobShape:
    reversals = read_reversals(wanted.reversals)
    details = {"seen": wanted.seen, "reversals": reversals.as_text()}
    with box() as (session, client):
        return JobShape.of_job(add_job(session, client, claim_id, JobKind.EXPORT, details))


@router.get("/files")
def list_files(box: Box, claim_id: int) -> list[ExportedShape]:
    """None once the claim is opened again, as they're then out of date."""
    with box() as (session, client):
        claim = get_own(session, Claim, client.id, claim_id)
        if claim.status is ClaimStatus.DRAFT:
            return []
        return [ExportedShape.model_validate(file) for file in list_exported(session, claim)]


@router.get("/files/{file_id}", response_class=Response)
def download(box: Box, store: Store, claim_id: int, file_id: int) -> Response:
    with box() as (session, client):
        name, content = read_exported(session, store, client, claim_id, file_id)
    headers = {"Content-Disposition": f'attachment; filename="{name}"'}
    return Response(content, media_type="application/json", headers=headers)
