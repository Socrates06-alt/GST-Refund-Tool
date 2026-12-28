"""Keeps uploaded files in a private folder, under names that can't be guessed."""

import re
from pathlib import Path
from uuid import uuid4

from sqlalchemy.orm import Session

_KEY = re.compile(r"[0-9a-f]{32}")
_ADDED, _REMOVED = "files added", "files removed"


class FileStore:
    def __init__(self, folder: Path) -> None:
        self.folder = folder
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)

    def _path(self, key: str) -> Path:
        if not _KEY.fullmatch(key):
            raise ValueError("not a stored file")
        return self.folder / key

    def read(self, key: str) -> bytes:
        return self._path(key).read_bytes()

    def add(self, session: Session, content: bytes) -> str:
        """Saves a file. It's taken away again if the action fails."""
        key = uuid4().hex
        path = self._path(key)
        session.info.setdefault(_ADDED, []).append(path)
        path.touch(mode=0o600)
        path.write_bytes(content)
        return key

    def remove(self, session: Session, key: str) -> None:
        """Removes a file, but only once the action is saved."""
        session.info.setdefault(_REMOVED, []).append(self._path(key))


def finish_files(session: Session) -> None:
    _delete(session.info.pop(_REMOVED, []))
    session.info.pop(_ADDED, None)


def undo_files(session: Session) -> None:
    _delete(session.info.pop(_ADDED, []))
    session.info.pop(_REMOVED, None)


def _delete(paths: list[Path]) -> None:
    for path in paths:
        path.unlink(missing_ok=True)
