"""What happens when an action fails halfway, or two people act at the same moment."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from alembic import command
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dates import Month
from app.core.file_kind import FileKind
from app.core.finding import Refused
from app.readers.master import MasterRow
from app.setup.claims import mark_exported, remove_claim, start_claim
from app.setup.clients import add_client
from app.setup.master import add_to_master, change_master
from app.setup.upload import add_file, remove_file
from app.storage.database import action
from app.storage.records import Outdated, get_own
from app.storage.tables import (
    Claim,
    Client,
    Filing,
    InwardInvoice,
    InwardRow,
    MasterEntry,
    TwoBDocument,
)
from tests.conftest import alembic_config
from tests.samples import workbooks as samples
from tests.setup.common import TODAY

MARCH = Month(2025, 3)
SOLES = MasterRow(samples.NORTHGATE[1], samples.NORTHGATE[0], "640620", "Inputs")
TWO_B = samples.to_bytes(samples.gstr_2b(samples.march().invoices))


def new_client(session):
    return add_client(session, "Sample Footwear Exports", samples.CLIENT, Filing.MONTHLY)


def upload(session, store, client, claim):
    return add_file(session, store, client, claim.id, FileKind.TWO_B, "2b.xlsx", TWO_B)


def test_tables_and_migrations_agree(engine, database_url):
    command.check(alembic_config(database_url))


def test_saved_work_is_there_when_opened_again(saved):
    with action(saved) as session:
        start_claim(session, new_client(session), MARCH, MARCH, today=TODAY)
    with action(saved) as session:
        assert session.scalar(select(Claim)).first == MARCH


def test_a_failed_action_leaves_nothing(saved, store):
    with pytest.raises(ConnectionError), action(saved) as session:
        client = new_client(session)
        upload(session, store, client, start_claim(session, client, MARCH, MARCH, today=TODAY))
        raise ConnectionError
    with action(saved) as session:
        assert session.scalar(select(Client)) is None
    assert list(store.folder.iterdir()) == []


def test_a_file_is_deleted_only_once_that_is_saved(saved, store):
    with action(saved) as session:
        client = new_client(session)
        claim = start_claim(session, client, MARCH, MARCH, today=TODAY)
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


def test_two_people_claiming_the_same_month(saved):
    with action(saved) as session:
        client = new_client(session)

    def claim():
        with action(saved) as session:
            return start_claim(session, client, MARCH, MARCH, today=TODAY)

    with ThreadPoolExecutor(1) as other_person:
        with action(saved) as session:
            start_claim(session, client, MARCH, MARCH, today=TODAY)
            second = other_person.submit(claim)
            with pytest.raises(TimeoutError):  # it waits until the first one is saved
                second.result(timeout=0.3)
        with pytest.raises(Refused, match="Already claimed"):
            second.result(timeout=10)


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
        claim = start_claim(session, client, MARCH, MARCH, today=TODAY)
        upload(session, store, client, claim)
        invoice = InwardInvoice(
            claim_id=claim.id,
            document_id=session.scalar(select(TwoBDocument.id).limit(1)),
            supply_type="", gstin=SOLES.gstin, name=SOLES.name, document_type="",
            number="NS/2207", port_code="", return_period=MARCH.as_period,
        )  # fmt: skip
        session.add(invoice)
        session.flush()
        row = InwardRow(
            invoice_id=invoice.id, position=1, hsn=entry.hsn, category=entry.category,
            blocked="", eligible="",
        )  # fmt: skip
        session.add(row)
        mark_exported(session, client, claim.id, claim.version)
    with action(saved) as session:
        changed = MasterRow(SOLES.gstin, SOLES.name, SOLES.hsn, "Capital Goods")
        change_master(session, client, entry.id, entry.version, changed)
    with Session(saved) as session:
        assert session.get(InwardRow, row.id).category == "Inputs"
