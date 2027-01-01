import pytest

from app.core.finding import Refused
from app.setup.items import list_items, remove_item, save_item
from app.storage.records import NotFound, Outdated


def refused(*args, **more):
    with pytest.raises(Refused) as error:
        save_item(*args, **more)
    return [(f.name, f.line, f.field) for f in error.value.findings]


def test_an_item(session, client):
    entry = save_item(session, client, "  Sandal   A ", " 6402 99 ")
    assert (entry.item, entry.hsn) == ("Sandal A", "640299")
    save_item(session, client, "sandal b", "6402", change=(entry.id, entry.version))
    assert [(one.item, one.hsn) for one in list_items(session, client)] == [("sandal b", "6402")]
    with pytest.raises(Outdated):
        remove_item(session, client, entry.id, entry.version - 1)
    remove_item(session, client, entry.id, entry.version)
    assert list_items(session, client) == []


def test_errors(session, client):
    save_item(session, client, "Sandal A", "640299")
    line = "Type 4, 6 or 8 digits"
    assert refused(session, client, "", "") == [
        ("Item missing", "Type the item's name", "item"), ("HSN missing", line, "hsn")]  # fmt: skip
    assert refused(session, client, "SANDAL  a", "BOX") == [
        ("Already in the list", "Change the HSN in that row instead", "item"),
        ("HSN invalid", line, "hsn"),
    ]


def test_each_client_has_its_own(session, client, other_client):
    entry = save_item(session, client, "Sandal A", "640299")
    save_item(session, other_client, "Sandal A", "640110")
    with pytest.raises(NotFound):
        remove_item(session, other_client, entry.id, entry.version)
