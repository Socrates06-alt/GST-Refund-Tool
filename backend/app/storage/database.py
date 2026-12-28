"""Opens the database, and saves each action fully or not at all."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.orm.exc import StaleDataError

from app.storage.file_store import finish_files, undo_files
from app.storage.records import Outdated


def open_database(url: str) -> Engine:
    return create_engine(url, pool_pre_ping=True, pool_size=10, max_overflow=20)


@contextmanager
def action(engine: Engine) -> Iterator[Session]:
    """One action of the client. If anything in it fails, nothing of it is saved."""
    with Session(engine, expire_on_commit=False) as session:
        try:
            yield session
            session.commit()
        except BaseException as error:
            session.rollback()
            undo_files(session)
            if isinstance(error, StaleDataError):
                raise Outdated from error  # someone else saved it a moment earlier
            raise
        finish_files(session)
