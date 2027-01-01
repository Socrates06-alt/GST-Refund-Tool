from pathlib import Path
from subprocess import CalledProcessError

import pytest
from sqlalchemy import create_engine, make_url, select, text

from app.setup.clients import add_client
from app.storage.backup import (
    choose,
    last_backup,
    list_backups,
    made_at,
    restore,
    save,
    save_if_due,
)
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


def test_choosing_a_backup(empty_database, tmp_path, monkeypatch, capsys):
    url, backups = empty_database, tmp_path / "backups"
    store = FileStore(tmp_path / "files")
    engine = open_database(url)
    with engine.begin() as connection:
        connection.execute(text("CREATE TABLE kept (name text)"))
    with action(engine) as session:
        old = store.add(session, b"old")
    save(url, store.folder, backups).rename(backups / "2025-03-31-020000")
    with action(engine) as session:
        session.execute(text("INSERT INTO kept VALUES ('later')"))
        later = store.add(session, b"later")
    engine.dispose()

    monkeypatch.setattr("builtins.input", lambda _: "")
    with pytest.raises(SystemExit, match="Nothing was changed"):
        choose(url, store.folder, backups)
    monkeypatch.setattr("builtins.input", lambda _: "1")
    choose(url, store.folder, backups)
    assert "31-03-2025 02:00" in capsys.readouterr().out
    with action(engine) as session:
        assert session.scalar(text("SELECT count(*) FROM kept")) == 0
    assert [file.name for file in store.folder.iterdir()] == [old]
    newest = list_backups(backups)[-1]  # what was there before
    assert (newest / "files" / later).read_bytes() == b"later"
    engine.dispose()


def test_a_backup_never_overwrites_files_in_use(store, tmp_path):
    Path(store.folder / "in use").touch()
    with pytest.raises(FileExistsError):
        restore("postgresql:///unused", store.folder, tmp_path)


def test_only_stored_files_can_be_read(store):
    with pytest.raises(ValueError, match="not a stored file"):
        store.read("../secret")


def test_one_backup_a_day_and_the_old_ones_go(saved, database_url, store, tmp_path):
    backups = tmp_path / "backups"
    for day in range(1, 16):
        (backups / f"2025-03-{day:02d}-020000").mkdir(parents=True)
    (backups / "2025-03-16-020000.unfinished").mkdir()
    (backups / "my notes").mkdir()
    made = save_if_due(database_url, store.folder, backups)
    assert save_if_due(database_url, store.folder, backups) is None
    assert last_backup(backups) == made_at(made)
    names = [one.name for one in list_backups(backups)]
    assert (len(names), names[0], names[-1]) == (14, "2025-03-03-020000", made.name)
    assert {one.name for one in backups.iterdir()} - set(names) == {"my notes"}


def test_the_old_ones_stay_if_the_new_one_fails(store, tmp_path):
    for day in range(1, 16):
        (tmp_path / f"2025-03-{day:02d}-020000").mkdir()
    with pytest.raises(CalledProcessError):
        save_if_due("postgresql+psycopg://no@127.0.0.1:1/none", store.folder, tmp_path)
    assert len(list_backups(tmp_path)) == 15
