import pytest

from app.core.finding import Refused
from app.lists.blocked_credit import BlockedAnswer
from app.setup.blocked_credit import list_answers, remove_answer, save_answer
from app.setup.wording import BLOCKED_OR_NOT
from app.storage.records import NotFound, Outdated

NO, YES = BlockedAnswer.NO, BlockedAnswer.YES


def test_add_change_and_remove(session, client):
    entry = save_answer(session, client, 8703, YES)
    assert (entry.hsn, entry.answer) == ("8703", "Yes")
    assert entry.item == "Motor cars and other vehicles for persons"
    change = (entry.id, entry.version)
    save_answer(session, client, "8703", NO, "Cars for resale", change=change)
    [saved] = list_answers(session, client)
    assert (saved.answer, saved.item) == ("No", "Cars for resale")
    with pytest.raises(Outdated):
        save_answer(session, client, "8703", YES, change=change)
    remove_answer(session, client, entry.id, entry.version)
    assert list_answers(session, client) == []


def test_an_hsn_not_on_the_built_in_list(session, client):
    assert save_answer(session, client, "640620", YES).item == ""


@pytest.mark.parametrize(
    ("hsn", "answer", "expected"),
    [
        ("", NO, ["HSN missing: Type 4, 6 or 8 digits"]),
        ("87", NO, ["HSN invalid: Type 4, 6 or 8 digits"]),
        ("8702", None, [f"Answer missing: {BLOCKED_OR_NOT}"]),
        ("8703", NO, ["Already in the list: Change the answer in that row instead"]),
        ("87", None, ["HSN invalid: Type 4, 6 or 8 digits",
                      f"Answer missing: {BLOCKED_OR_NOT}"]),
    ],
)  # fmt: skip
def test_errors(session, client, hsn, answer, expected):
    save_answer(session, client, "8703", YES)
    with pytest.raises(Refused) as error:
        save_answer(session, client, hsn, answer)
    assert [f"{f.name}: {f.line}" for f in error.value.findings] == expected


def test_each_client_has_its_own(session, client, other_client):
    entry = save_answer(session, client, "8703", YES)
    assert save_answer(session, other_client, "8703", NO)
    with pytest.raises(NotFound):
        remove_answer(session, other_client, entry.id, entry.version)
