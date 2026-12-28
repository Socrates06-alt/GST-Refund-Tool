"""Long work done in the background, and what went wrong anywhere in the tool."""

from datetime import datetime
from enum import StrEnum

from sqlalchemy import ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.storage.tables.base import Base, choice


class JobKind(StrEnum):
    UPLOAD = "Upload"
    FILL = "Fill 1A"
    EXPORT = "Create the JSON"


class JobStatus(StrEnum):
    WAITING = "Waiting"
    WORKING = "Working"
    DONE = "Done"
    FAILED = "Failed"


class Job(Base):
    __tablename__ = "jobs"

    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    kind: Mapped[JobKind] = mapped_column(choice(JobKind))
    details: Mapped[dict] = mapped_column(default=dict)  # what the work needs to know
    stored_as: Mapped[str | None]  # the uploaded file, until the work is done
    status: Mapped[JobStatus] = mapped_column(choice(JobStatus), default=JobStatus.WAITING)
    tries: Mapped[int] = mapped_column(default=0)

    # Shown to the client meanwhile
    step: Mapped[str] = mapped_column(default="")
    number: Mapped[int] = mapped_column(default=0)
    of: Mapped[int] = mapped_column(default=0)
    errors: Mapped[list] = mapped_column(default=list)  # why it failed
    added_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Failure(Base):
    """Something that should never happen, kept for whoever repairs the tool."""

    __tablename__ = "failures"

    place: Mapped[str]
    details: Mapped[str]
    at: Mapped[datetime] = mapped_column(server_default=func.now())
