import pytest

from app.core.finding import Refused
from app.readers.errors import FileError
from app.setup.items import (
    check_items,
    list_items,
    remove_item,
    save_item,
    upload_items,
    usable_items,
)
from app.storage.records import NotFound, Outdated
from tests.samples import workbooks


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


def upload(session, client, *rows, **more):
    upload_items(session, client, workbooks.to_bytes(workbooks.items(rows, **more)))
    entries = list_items(session, client)
    found = check_items(entries)
    return [(e.item, e.hsn, [f.name for f in its]) for e, its in zip(entries, found, strict=True)]


def test_an_upload_keeps_bad_rows_but_marks_them(session, client):
    rows = [("Sandal A", 640299), ("SANDAL  a", "6402 99"), ("Glue", "BOX"), ("Bag", None)]
    assert upload(session, client, *rows, (None, "3506")) == [
        ("", "3506", ["Item missing"]),
        ("Bag", "", ["HSN missing"]),
        ("Glue", "BOX", ["HSN invalid"]),
        ("Sandal A", "640299", []),
    ]
    assert usable_items(session, client) == {"sandal a": "640299"}


def test_uploading_again_adds_only_new_rows(session, client):
    save_item(session, client, "Sandal A", "640299")
    again = upload(session, client, ("sandal a", "640299"), ("Glue", "3506"), hsn="HSN")
    assert again == [("Glue", "3506", []), ("Sandal A", "640299", [])]


def test_an_item_with_two_hsns_is_not_used_until_one_is_left(session, client):
    save_item(session, client, "Sandal A", "640299")
    assert upload(session, client, ("Sandal A", "640110"), ("Sandal A", "BOX")) == [
        ("Sandal A", "640299", ["Two HSNs"]),
        ("Sandal A", "640110", ["Two HSNs"]),
        ("Sandal A", "BOX", ["HSN invalid"]),
    ]
    assert usable_items(session, client) == {}
    first = list_items(session, client)[0]
    remove_item(session, client, first.id, first.version)
    assert usable_items(session, client) == {"sandal a": "640110"}


@pytest.mark.parametrize(
    ("content", "error"),
    [
        (b"not excel", "Can't read the file"),
        (workbooks.to_bytes(workbooks.items([])), "No rows in this file"),
        (workbooks.to_bytes(workbooks.items([("A", "6402")], hsn="Code")), "Columns missing"),
    ],
)
def test_files_that_cannot_be_used(session, client, content, error):
    with pytest.raises(FileError) as refusal:
        upload_items(session, client, content)
    assert refusal.value.finding.name == error
    assert list_items(session, client) == []


def test_an_upload_goes_only_to_its_client(session, client, other_client):
    save_item(session, other_client, "Sandal A", "640110")
    assert upload(session, client, ("Sandal A", "640299")) == [("Sandal A", "640299", [])]
    assert usable_items(session, other_client) == {"sandal a": "640110"}
