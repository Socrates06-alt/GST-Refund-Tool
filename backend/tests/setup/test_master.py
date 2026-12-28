from dataclasses import replace

import pytest

from app.readers.errors import FileError
from app.readers.master import MasterRow
from app.setup.master import (
    add_to_master,
    change_master,
    list_master,
    remove_from_master,
    upload_master,
)
from app.storage.records import NotFound, Outdated
from tests.samples import workbooks as samples

NAME, GSTIN = samples.NORTHGATE
SOLES = MasterRow(GSTIN, NAME, "640620", "Inputs")


def shown(session, client):
    rows = list_master(session, client)
    return [(entry.hsn, entry.category, [f.name for f in found]) for entry, found in rows]


def test_upload_keeps_bad_rows_but_marks_them(session, client):
    rows = [(samples.NORTHGATE, 640620, "Inputs"), (samples.NORTHGATE, "BOX", "Inputs")]
    upload_master(session, client, samples.to_bytes(samples.master([*rows, rows[0]])))
    assert shown(session, client) == [
        ("640620", "Inputs", []),
        ("BOX", "Inputs", ["HSN invalid"]),
    ]


def test_uploading_again_adds_only_new_rows(session, client):
    first = [(samples.NORTHGATE, 640620, "Inputs")]
    upload_master(session, client, samples.to_bytes(samples.master(first)))
    more = [*first, (samples.KESTREL, 350691, "Inputs")]
    upload_master(session, client, samples.to_bytes(samples.master(more)))
    assert [hsn for hsn, _, _ in shown(session, client)] == ["640620", "350691"]


def test_an_unreadable_file_changes_nothing(session, client):
    add_to_master(session, client, SOLES)
    with pytest.raises(FileError):
        upload_master(session, client, b"not excel")
    assert len(shown(session, client)) == 1


def test_typed_rows_follow_the_same_rules(session, client):
    entry = add_to_master(session, client, MasterRow.clean(GSTIN.lower(), NAME, 640620.0, "inputs"))
    assert add_to_master(session, client, SOLES) is entry
    change_master(session, client, entry.id, entry.version, replace(SOLES, category=""))
    assert shown(session, client) == [("640620", "", ["Category missing"])]


def test_a_change_that_repeats_a_row_keeps_one(session, client):
    add_to_master(session, client, SOLES)
    other = add_to_master(session, client, replace(SOLES, category="Capital Goods"))
    assert [names for _, _, names in shown(session, client)] == [["Two categories"]] * 2
    change_master(session, client, other.id, other.version, SOLES)
    assert shown(session, client) == [("640620", "Inputs", [])]


def test_two_people_on_one_row(session, client):
    entry = add_to_master(session, client, SOLES)
    seen = entry.version
    change_master(session, client, entry.id, seen, replace(SOLES, category="Capital Goods"))
    with pytest.raises(Outdated) as error:
        change_master(session, client, entry.id, seen, replace(SOLES, hsn="6402"))
    assert error.value.record.category == "Capital Goods"
    with pytest.raises(Outdated):
        remove_from_master(session, client, entry.id, seen)


def test_each_client_has_its_own(session, client, other_client):
    entry = add_to_master(session, client, SOLES)
    assert shown(session, other_client) == []
    with pytest.raises(NotFound):
        remove_from_master(session, other_client, entry.id, entry.version)
    remove_from_master(session, client, entry.id, entry.version)
    assert shown(session, client) == []
