"""Does the work that takes long, apart from the web app so the screens stay fast.

    python -m app.web.worker

Several can run at once. Each job is done by one of them, and the jobs of one claim are done in
the order they were given. If a worker stops halfway, nothing of that job was saved, and the next
one starts it again.
"""

import contextlib
import logging
import time
from collections.abc import Callable
from dataclasses import asdict

from sqlalchemy import Connection, Engine, exists, func, select, update
from sqlalchemy.orm import Session, aliased

from app import config
from app.core.dates import Month
from app.core.file_kind import FileKind
from app.core.progress import Tell
from app.export.claim import create_files
from app.export.reversals import read_reversals
from app.inward.claim import fill_claim as fill_inward
from app.outward.claim import fill_claim as fill_outward
from app.setup.clients import get_client
from app.setup.upload import add_file, remove_file
from app.storage.database import action, open_database
from app.storage.file_store import FileStore
from app.storage.tables import Claim, Client, Job, JobKind, JobStatus
from app.web.answers import WENT_WRONG, findings_of, save_failure

MOST_TRIES = 2
WAIT_SECONDS = 0.2
_JOBS = 1  # keeps these locks apart from any others in the database
_OPEN = (JobStatus.WAITING, JobStatus.WORKING)


def _upload(session: Session, store: FileStore, client: Client, job: Job, tell: Tell) -> None:
    what = job.details
    content = store.read(job.stored_as)
    args = (session, store, client, job.claim_id, what["name"], content, tell)
    add_file(
        *args,
        place=FileKind(what["place"]) if what.get("place") else None,
        place_month=Month.read(what["place_month"]) if what.get("place_month") else None,
    )
    if what["instead_of"]:  # only now, so a month that stays keeps its due date
        remove_file(session, store, client, job.claim_id, what["instead_of"])


def _fill(session: Session, store: FileStore, client: Client, job: Job, tell: Tell) -> None:
    """Both sides or neither, as it's one change in the database."""
    sides = fill_inward, fill_outward
    for place, fill in enumerate(sides):

        def tell_of_all(step: str, number: int, of: int, before: int = place) -> None:
            tell(step, before * of + number, len(sides) * of)

        fill(session, client, job.claim_id, tell_of_all)


def _export(session: Session, store: FileStore, client: Client, job: Job, tell: Tell) -> None:
    reversals = read_reversals(job.details["reversals"])
    create_files(session, store, client, job.claim_id, job.details["seen"], reversals, tell=tell)


_WORK: dict[JobKind, Callable[[Session, FileStore, Client, Job, Tell], None]] = {
    JobKind.UPLOAD: _upload,
    JobKind.FILL: _fill,
    JobKind.EXPORT: _export,
}


def do_next_job(engine: Engine, store: FileStore) -> bool:
    """Does one job, if there's any to do."""
    with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as held:
        try:
            job_id = _take(held)
            if job_id is None:
                return False
            _do(engine, store, held, job_id)
            return True
        finally:
            let_go(held)


def let_go(held: Connection) -> None:
    held.execute(select(func.pg_advisory_unlock_all()))


def _take(held: Connection) -> int | None:
    """The first job no one is doing. The database lets go of it if this worker stops."""
    earlier = aliased(Job)
    in_turn = ~exists().where(
        earlier.claim_id == Job.claim_id, earlier.id < Job.id, earlier.status.in_(_OPEN)
    )
    waiting = select(Job.id).where(Job.status.in_(_OPEN), in_turn).order_by(Job.id)
    for job_id in held.scalars(waiting).all():
        if held.scalar(select(func.pg_try_advisory_lock(_JOBS, job_id))):
            still = select(Job.id).where(Job.id == job_id, Job.status.in_(_OPEN))
            if held.scalar(still):
                return job_id
            let_go(held)  # another worker just finished it
    return None


def _do(engine: Engine, store: FileStore, held: Connection, job_id: int) -> None:
    def save(**values: object) -> None:
        held.execute(update(Job).where(Job.id == job_id).values(**values))

    def tell(step: str, number: int, of: int) -> None:
        save(step=step, number=number, of=of)

    tries = held.scalar(select(Job.tries).where(Job.id == job_id)) + 1
    save(status=JobStatus.WORKING, tries=tries)
    try:
        if tries > MOST_TRIES:
            raise RuntimeError("the worker stopped each time it did this job")
        with action(engine) as session:
            job, client = _open(session, job_id)
            _WORK[job.kind](session, store, client, job, tell)
            _finish(session, store, job, JobStatus.DONE)
    except Exception as error:
        known = findings_of(error)
        if known is None:
            save_failure(engine, f"job {job_id}", error)
        findings = known[1] if known else [WENT_WRONG]
        with action(engine) as session:
            if job := session.get(Job, job_id):  # it goes if the claim is removed
                job.errors = [asdict(finding) for finding in findings]
                _finish(session, store, job, JobStatus.FAILED)


def _open(session: Session, job_id: int) -> tuple[Job, Client]:
    job = session.get_one(Job, job_id)
    return job, get_client(session, session.get_one(Claim, job.claim_id).client_id)


def _finish(session: Session, store: FileStore, job: Job, status: JobStatus) -> None:
    if job.stored_as:
        store.remove(session, job.stored_as)
        job.stored_as = None
    job.status = status


def work(engine: Engine, store: FileStore) -> None:
    while True:
        try:
            if not do_next_job(engine, store):
                time.sleep(WAIT_SECONDS)
        except Exception:  # such as the database being restarted
            logging.getLogger("gst").exception("the worker couldn't look for work")
            time.sleep(5)


if __name__ == "__main__":
    logging.basicConfig()
    with contextlib.suppress(KeyboardInterrupt):
        work(open_database(config.database_url()), FileStore(config.files_folder()))
