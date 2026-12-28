"""Work that takes long is saved as a job, and done by app/web/worker.py."""

from sqlalchemy.orm import Session

from app.setup.claims import NotAllowed
from app.storage.records import NotFound, get_own
from app.storage.tables import Claim, ClaimStatus, Client, Job, JobKind


def add_job(
    session: Session,
    client: Client,
    claim_id: int,
    kind: JobKind,
    details: dict | None = None,
    stored_as: str | None = None,
) -> Job:
    claim = get_own(session, Claim, client.id, claim_id)  # the job itself holds it, when it starts
    if claim.status is not ClaimStatus.DRAFT:
        raise NotAllowed
    job = Job(claim_id=claim.id, kind=kind, details=details or {}, stored_as=stored_as)
    session.add(job)
    session.flush()
    return job


def get_job(session: Session, client: Client, claim_id: int, job_id: int) -> Job:
    claim = get_own(session, Claim, client.id, claim_id)
    job = session.get(Job, job_id)
    if job is None or job.claim_id != claim.id:
        raise NotFound
    return job
