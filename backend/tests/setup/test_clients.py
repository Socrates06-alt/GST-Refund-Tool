import pytest
from sqlalchemy import func, select

from app.core.dates import Month
from app.core.finding import Refused
from app.lists.blocked_credit import BlockedAnswer
from app.readers.master import MasterRow
from app.setup.blocked_credit import save_answer
from app.setup.clients import add_client, list_clients, remove_client
from app.setup.master import add_to_master
from app.storage.file_store import finish_files
from app.storage.tables import (
    BlockedCreditAnswer,
    Claim,
    ClaimFile,
    ClaimStatus,
    Filing,
    MasterEntry,
)
from tests.samples.workbooks import CLIENT, NORTHGATE, OTHER_CLIENT
from tests.setup.common import claim_for


def refused(session, name="Sample", gstin=OTHER_CLIENT, filing=Filing.MONTHLY):
    with pytest.raises(Refused) as error:
        add_client(session, name, gstin, filing)
    return [(finding.name, finding.line) for finding in error.value.findings]


def test_a_good_client_is_cleaned_and_added(session):
    client = add_client(session, "  Sample   Exports ", CLIENT.lower(), Filing.MONTHLY)
    assert (client.name, client.gstin) == ("Sample Exports", CLIENT)


@pytest.mark.parametrize(
    ("given", "expected"),
    [
        ({"name": " "}, ("Name missing", "Type the GST name")),
        ({"gstin": ""}, ("GSTIN missing", "Type all 15 characters")),
        ({"gstin": "32AAA"}, ("GSTIN invalid", "It must look like 32AAAAA0001A1Z5")),
        (
            {"gstin": CLIENT[:14] + ("0" if CLIENT[14] != "0" else "1")},
            ("GSTIN mistyped", "Correct it from the GST certificate"),
        ),
        (
            {"filing": Filing.QUARTERLY},
            ("Can't be added yet", "Only clients who file monthly can be added"),
        ),
    ],
)
def test_errors(session, given, expected):
    assert refused(session, **given) == [expected]


def test_the_same_gstin_again(session, client):
    line = "Open Sample Footwear Exports from the list"
    assert refused(session, gstin=CLIENT) == [("Already added", line)]


def test_all_errors_come_together(session):
    assert len(refused(session, "", "", Filing.QUARTERLY)) == 3


def test_the_list_shows_each_latest_claim(session, client, other_client):
    claim_for(session, client, Month(2025, 1))
    latest = claim_for(session, client, Month(2025, 2), Month(2025, 3))
    assert list_clients(session) == [(other_client, None), (client, latest)]


def test_removing_a_client_takes_everything_of_theirs(session, store, client, other_client):
    for one in (client, other_client):
        claims = [claim_for(session, one, Month(2025, month)) for month in (1, 2, 3)]
        claims[0].status, claims[1].status = ClaimStatus.FILED, ClaimStatus.EXPORTED
        add_to_master(session, one, MasterRow(NORTHGATE[1], NORTHGATE[0], "640620", "Inputs"))
        save_answer(session, one, "8703", BlockedAnswer.NO, found_in=claims[0])
        for claim in claims:
            file = ClaimFile(name="a.xlsx", claim_id=claim.id, stored_as=store.add(session, b"-"))
            session.add(file)
    session.flush()
    remove_client(session, store, client)
    finish_files(session)
    assert [one for one, _ in list_clients(session)] == [other_client]
    for table, left in ((Claim, 3), (MasterEntry, 1), (BlockedCreditAnswer, 1), (ClaimFile, 3)):
        assert session.scalar(select(func.count()).select_from(table)) == left
    assert len(list(store.folder.iterdir())) == 3
    assert add_client(session, client.name, CLIENT, Filing.MONTHLY)
