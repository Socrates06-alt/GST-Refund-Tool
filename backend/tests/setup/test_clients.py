import pytest

from app.core.dates import Month
from app.core.finding import Refused
from app.setup.claims import start_claim
from app.setup.clients import add_client, list_clients
from app.storage.tables import Filing
from tests.samples.workbooks import CLIENT, OTHER_CLIENT
from tests.setup.common import TODAY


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
            ("GSTIN mistyped", "Check it with the GST certificate"),
        ),
        ({"filing": Filing.QUARTERLY}, ("Can't be added yet", "Only monthly filers for now")),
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
    start_claim(session, client, Month(2025, 1), Month(2025, 1), today=TODAY)
    latest = start_claim(session, client, Month(2025, 2), Month(2025, 3), today=TODAY)
    assert list_clients(session) == [(other_client, None), (client, latest)]
