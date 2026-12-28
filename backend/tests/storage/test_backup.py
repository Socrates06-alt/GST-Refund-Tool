from pathlib import Path

import pytest
from sqlalchemy import create_engine, make_url, select, text

from app.setup.clients import add_client
from app.storage.backup import restore, save
from app.storage.database import action, open_database
from app.storage.file_store import FileStore
from app.storage.tables import Client, Filing
from tests.samples.workbooks import CLIENT


@pytest.fixture
def empty_database(database_url):
    """A second database, only for this test."""
    server = create_engine(database_url, isolation_level="AUTOCOMMIT")
    name = f"{make_url(database_url).database}_restored"
    with server.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{name}"'))
        connection.execute(text(f'CREATE DATABASE "{name}"'))
    yield make_url(database_url).set(database=name).render_as_string(hide_password=False)
    with server.connect() as connection:
        connection.execute(text(f'DROP DATABASE "{name}" WITH (FORCE)'))
    server.dispose()


def test_a_backup_can_be_brought_back(saved, database_url, empty_database, store, tmp_path):
    with action(saved) as session:
        add_client(session, "Sample Footwear Exports", CLIENT, Filing.MONTHLY)
        key = store.add(session, b"a file")
    backup = save(database_url, store.folder, tmp_path / "backups")

    restored = tmp_path / "restored"
    restore(empty_database, restored, backup)
    engine = open_database(empty_database)
    with action(engine) as session:
        assert session.scalar(select(Client.gstin)) == CLIENT
    engine.dispose()
    assert FileStore(restored).read(key) == b"a file"


def test_a_backup_never_overwrites_files_in_use(store, tmp_path):
    Path(store.folder / "in use").touch()
    with pytest.raises(FileExistsError):
        restore("postgresql:///unused", store.folder, tmp_path)


def test_only_stored_files_can_be_read(store):
    with pytest.raises(ValueError, match="not a stored file"):
        store.read("../secret")
