"""What happens when an action fails halfway, or two people act at the same moment."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from alembic import command
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dates import Month
from app.core.finding import Refused
from app.inward.claim import fill_claim
from app.readers.master import MasterRow
from app.setup.claims import mark_exported, remove_claim, start_claim
from app.setup.clients import add_client
from app.setup.master import add_to_master, change_master
from app.setup.upload import add_file, check_claim_files, remove_file, set_ticks
from app.storage.database import action
from app.storage.records import Outdated, get_own
from app.storage.tables import (
    Claim,
    Client,
    Filing,
    InwardRow,
    MasterEntry,
)
from tests.conftest import alembic_config
from tests.samples import workbooks as samples
from tests.setup.common import add_outward, claim_for

MARCH = Month(2025, 3)
SOLES = MasterRow(samples.NORTHGATE[1], samples.NORTHGATE[0], "640620", "Inputs")
TWO_B = samples.to_bytes(samples.gstr_2b(samples.march().invoices))


def new_client(session):
    return add_client(session, "Sample Footwear Exports", samples.CLIENT, Filing.MONTHLY)


def upload(session, store, client, claim):
    return add_file(session, store, client, claim.id, "2b.xlsx", TWO_B)


def test_tables_and_migrations_agree(engine, database_url):
    command.check(alembic_config(database_url))


def test_saved_work_is_there_when_opened_again(saved):
    with action(saved) as session:
        claim_for(session, new_client(session), MARCH)
    with action(saved) as session:
        assert session.scalar(select(Claim)).first == MARCH


def test_a_failed_action_leaves_nothing(saved, store):
    with pytest.raises(ConnectionError), action(saved) as session:
        client = new_client(session)
        upload(session, store, client, claim_for(session, client, MARCH))
        raise ConnectionError
    with action(saved) as session:
        assert session.scalar(select(Client)) is None
    assert list(store.folder.iterdir()) == []


def test_a_file_is_deleted_only_once_that_is_saved(saved, store):
    with action(saved) as session:
        client = new_client(session)
        claim = claim_for(session, client, MARCH)
        file = upload(session, store, client, claim)
    with pytest.raises(ConnectionError), action(saved) as session:
        remove_file(session, store, client, claim.id, file.id)
        raise ConnectionError
    assert store.read(file.stored_as) == TWO_B
    with action(saved) as session:
        remove_claim(session, store, client, claim.id, claim.version)
    assert list(store.folder.iterdir()) == []


def at_once(*tasks):
    """Runs the tasks at the same moment, and gives what each returned or raised."""
    start = Barrier(len(tasks))

    def run(task):
        start.wait()
        try:
            return task()
        except Exception as error:
            return error

    with ThreadPoolExecutor(len(tasks)) as pool:
        return list(pool.map(run, tasks))


def test_two_people_claiming_the_same_month(saved, store):
    with action(saved) as session:
        client = new_client(session)
        first, second = (start_claim(session, client) for _ in range(2))

    def claim(session, claim):
        return upload(session, store, client, claim)

    def claim_too():
        with action(saved) as session:
            claim(session, second)

    with ThreadPoolExecutor(1) as other_person:
        with action(saved) as session:
            claim(session, first)
            waiting = other_person.submit(claim_too)
            with pytest.raises(TimeoutError):  # it waits until the first one is saved
                waiting.result(timeout=0.3)
        waiting.result(timeout=10)
    with action(saved) as session:
        assert session.get(Claim, first.id).first == MARCH
        shown = session.get(Claim, second.id)
        assert shown.months == []
        [found] = check_claim_files(session, client, shown).files.values()
        assert found.name == "Already claimed"


def test_two_people_adding_the_same_client(saved):
    def add():
        with action(saved) as session:
            return new_client(session)

    results = at_once(add, add)
    assert {type(result) for result in results} == {Client, Refused}


def test_two_people_changing_the_same_row(saved):
    with action(saved) as session:
        client = new_client(session)
        entry = add_to_master(session, client, SOLES)
    both_read = Barrier(2)

    def change(category):
        with action(saved) as session:
            get_own(session, MasterEntry, client.id, entry.id)
            both_read.wait()
            row = MasterRow(SOLES.gstin, SOLES.name, SOLES.hsn, category)
            return change_master(session, client, entry.id, entry.version, row)

    results = at_once(lambda: change("Capital Goods"), lambda: change("Input Services"))
    assert {type(result) for result in results} == {MasterEntry, Outdated}


def test_changing_the_master_does_not_reach_an_exported_claim(saved, store):
    with action(saved) as session:
        client = new_client(session)
        entry = add_to_master(session, client, SOLES)
        claim = claim_for(session, client, MARCH)
        upload(session, store, client, claim)
        add_outward(session, store, client, claim.id)
        set_ticks(session, client, claim.id, final_2b=True, register=True)
        fill_claim(session, client, claim.id)
        mark_exported(session, client, claim.id, claim.version)
    with action(saved) as session:
        changed = MasterRow(SOLES.gstin, SOLES.name, SOLES.hsn, "Capital Goods")
        change_master(session, client, entry.id, entry.version, changed)
    with Session(saved) as session:
        query = select(InwardRow.category).where(InwardRow.hsn == SOLES.hsn)
        assert set(session.scalars(query)) == {"Inputs"}
