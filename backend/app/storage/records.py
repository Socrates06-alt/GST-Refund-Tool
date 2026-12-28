"""Getting a record safely: only the client's own, and only if no one has changed it since."""

from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.storage.tables.base import Base


class NotFound(Exception):
    """There's no such record for this client."""


class Outdated(Exception):
    """Someone else changed the record first. It has the new values, to show before trying again."""

    def __init__(self, record: Base | None = None) -> None:
        super().__init__("changed by someone else")
        self.record = record


class HasClient(Protocol):
    id: int
    client_id: int


def get_own[R: HasClient](
    session: Session, table: type[R], client_id: int, record_id: int, *, lock: bool = False
) -> R:
    """The record, if it belongs to this client. Locking holds off others until this is saved.

    New files and jobs can still be added to a locked claim, so uploading never has to wait.
    """
    query = select(table).where(table.id == record_id, table.client_id == client_id)
    if lock:
        query = query.with_for_update(key_share=True).execution_options(populate_existing=True)
    record = session.scalar(query)
    if record is None:
        raise NotFound
    return record


def check_version(record: Base, seen: int) -> None:
    """The version is the one on the client's screen when they made the change."""
    if record.version != seen:
        raise Outdated(record)
