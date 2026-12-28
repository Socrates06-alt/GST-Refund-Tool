from datetime import date

import pytest

from app.core.dates import Month
from app.core.finding import Refused
from app.setup import claims
from app.setup.claims import NotAllowed, list_claims, save_earlier_claim, start_claim
from app.storage.records import NotFound, Outdated
from app.storage.tables import ClaimStatus
from tests.setup.common import TODAY

FEB, MAR, APR, MAY = (Month(2025, number) for number in range(2, 6))


@pytest.fixture
def march(session, client):
    return start_claim(session, client, MAR, MAR, today=TODAY)


def test_a_new_claim(session, client):
    changed = {APR: date(2025, 5, 25)}
    claim = start_claim(session, client, MAR, MAY, changed, today=TODAY)
    assert claim.status is ClaimStatus.DRAFT
    assert [(m.month, m.due_date) for m in claim.months] == [
        (MAR, date(2025, 4, 20)),
        (APR, date(2025, 5, 25)),
        (MAY, date(2025, 6, 20)),
    ]


def test_a_month_already_claimed(session, client, march):
    with pytest.raises(Refused, match="March 2025 is in the claim for March 2025"):
        start_claim(session, client, FEB, MAR, today=TODAY)


def test_another_client_may_claim_the_same_month(session, march, other_client):
    assert start_claim(session, other_client, MAR, MAR, today=TODAY)


def test_from_draft_to_filed_and_back(session, client, march):
    for move, status in [
        (claims.mark_exported, "Exported"),
        (claims.mark_filed, "Filed"),
        (claims.remove_filed_mark, "Exported"),
        (claims.open_again, "Draft"),
    ]:
        assert move(session, client, march.id, march.version).status == status


def test_moves_that_are_not_allowed(session, client, march):
    for move in (claims.mark_filed, claims.open_again, claims.remove_filed_mark):
        with pytest.raises(NotAllowed):
            move(session, client, march.id, march.version)
    claims.mark_exported(session, client, march.id, march.version)
    claims.mark_filed(session, client, march.id, march.version)
    with pytest.raises(NotAllowed):  # its filed mark must be removed first
        claims.open_again(session, client, march.id, march.version)


def test_removing_a_draft_frees_its_month(session, store, client, march):
    claims.remove_claim(session, store, client, march.id, march.version)
    assert start_claim(session, client, MAR, MAR, today=TODAY)


def test_an_exported_claim_cannot_be_removed(session, store, client, march):
    claims.mark_exported(session, client, march.id, march.version)
    with pytest.raises(NotAllowed):
        claims.remove_claim(session, store, client, march.id, march.version)


def test_an_earlier_claim_can_be_changed_and_removed(session, store, client):
    claim = save_earlier_claim(session, client, FEB, MAR, today=TODAY)
    seen = claim.version
    # Its own months don't count as already claimed
    save_earlier_claim(session, client, MAR, APR, change=(claim.id, seen), today=TODAY)
    assert (claim.first, claim.last) == (MAR, APR)
    assert claim.version > seen
    claims.remove_claim(session, store, client, claim.id, claim.version)
    assert list_claims(session, client) == []


def test_an_earlier_claim_counts_as_filed(session, client):
    claim = save_earlier_claim(session, client, MAR, MAR, today=TODAY)
    with pytest.raises(Refused, match="Too early"):
        start_claim(session, client, FEB, FEB, today=TODAY)
    with pytest.raises(NotAllowed):
        claims.remove_filed_mark(session, client, claim.id, claim.version)


def test_latest_claim_comes_first(session, client, march):
    may = start_claim(session, client, MAY, MAY, today=TODAY)
    february = start_claim(session, client, FEB, FEB, today=TODAY)
    assert list_claims(session, client) == [may, march, february]


def test_another_clients_claim_cannot_be_reached(session, march, other_client):
    with pytest.raises(NotFound):
        claims.get_draft(session, other_client, march.id)
    with pytest.raises(NotFound):
        claims.mark_exported(session, other_client, march.id, march.version)


def test_an_old_screen_cannot_change_a_claim(session, client, march):
    seen = march.version
    claims.mark_exported(session, client, march.id, seen)
    with pytest.raises(Outdated) as error:
        claims.mark_filed(session, client, march.id, seen)
    assert error.value.record.status is ClaimStatus.EXPORTED
