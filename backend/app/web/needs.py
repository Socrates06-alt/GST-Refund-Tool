"""What every route needs: the saved data, the files, and a way to give work to the background."""

from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from functools import partial
from typing import Annotated

from fastapi import Depends, Request, UploadFile
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from app.core.finding import Finding, Refused
from app.setup.accounts import signed_in
from app.setup.clients import get_client
from app.storage.database import action
from app.storage.file_store import FileStore
from app.storage.tables import Account, Client

LARGEST_MB = 50
COOKIE = "gst-sign-in"


def _act(request: Request) -> Callable[[], AbstractContextManager[Session]]:
    return partial(action, request.app.state.engine)


def _store(request: Request) -> FileStore:
    return request.app.state.store


def who_is_it(request: Request) -> Account:
    """Every request but signing in itself needs this."""
    with action(request.app.state.engine) as session:
        return signed_in(session, request.cookies.get(COOKIE))


@contextmanager
def _open_box(engine: Engine, client_id: int) -> Iterator[tuple[Session, Client]]:
    with action(engine) as session:
        yield session, get_client(session, client_id)


def _box(request: Request, client_id: int) -> Callable[[], AbstractContextManager]:
    return partial(_open_box, request.app.state.engine, client_id)


# Used as "with act() as session:". It's saved when the block ends, before the answer is sent
Act = Annotated[Callable[[], AbstractContextManager[Session]], Depends(_act)]
# The same, for one client: "with box() as (session, client):"
Box = Annotated[Callable[[], AbstractContextManager[tuple[Session, Client]]], Depends(_box)]
Store = Annotated[FileStore, Depends(_store)]


def read_upload(file: UploadFile) -> bytes:
    content = file.file.read(LARGEST_MB * 1024 * 1024 + 1)
    if len(content) > LARGEST_MB * 1024 * 1024:
        raise Refused(Finding("File too big", f"Upload a file under {LARGEST_MB} MB", "file"))
    return content
