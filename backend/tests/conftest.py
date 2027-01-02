"""Tests that save data run on a real PostgreSQL database, given in TEST_DATABASE_URL.

Everything in that database is deleted, so it must be one kept only for tests.
"""

import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.setup.accounts import start
from app.setup.clients import add_client
from app.storage.database import action, open_database
from app.storage.file_store import FileStore
from app.storage.tables import Account, Base, Filing
from tests.samples import workbooks as samples

BACKEND = Path(__file__).parents[1]
EMAIL = "someone@example.com"


def signed_in_cookie(engine) -> str:
    """Someone who's already signed in, without the slow check of a password."""
    with action(engine) as session:
        account = Account(email=EMAIL, password="none")
        session.add(account)
        session.flush()
        return start(session, account.id)


def alembic_config(url: str) -> Config:
    config = Config(toml_file=BACKEND / "pyproject.toml")
    config.attributes["url"] = url
    return config


def pytest_addoption(parser):
    parser.addoption("--part", help="only this part of the tests, such as 1/4")


def pytest_collection_modifyitems(config, items):
    """Deals them out one by one, so each part takes about as long, and none is missed."""
    if wanted := config.getoption("--part"):
        part, parts = map(int, wanted.split("/"))
        config.hook.pytest_deselected(
            items=[t for n, t in enumerate(items) if n % parts != part - 1]
        )
        items[:] = items[part - 1 :: parts]


@pytest.fixture(scope="session")
def database_url():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.fail("Set TEST_DATABASE_URL to an empty PostgreSQL database. See README.md")
    return url


@pytest.fixture(scope="session")
def engine(database_url):
    engine = open_database(database_url)
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE; CREATE SCHEMA public"))
    command.upgrade(alembic_config(database_url), "head")
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine):
    """Nothing done in the test is kept."""
    with engine.connect() as connection:
        outer = connection.begin()
        with Session(
            connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        ) as session:
            yield session
        outer.rollback()


@pytest.fixture
def saved(engine):
    """For tests of saving itself. Everything is deleted afterwards."""
    yield engine
    tables = ", ".join(table.name for table in Base.metadata.sorted_tables)
    with engine.begin() as connection:
        connection.execute(text(f"TRUNCATE {tables} RESTART IDENTITY"))


@pytest.fixture
def store(tmp_path):
    return FileStore(tmp_path / "files")


@pytest.fixture
def client(session):
    return add_client(session, "Sample Footwear Exports", samples.CLIENT, Filing.MONTHLY)


@pytest.fixture
def other_client(session):
    return add_client(session, "Maple Bag Makers", samples.OTHER_CLIENT, Filing.MONTHLY)
