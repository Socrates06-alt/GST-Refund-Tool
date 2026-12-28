"""Filling a claim from its saved files, and filling it again after a change."""

from dataclasses import replace
from decimal import Decimal as D

import pytest
from sqlalchemy import func, select

from app.core.dates import Month
from app.core.file_kind import FileKind
from app.core.source import Source
from app.inward.claim import fill_claim
from app.setup.claims import NotAllowed, mark_exported, start_claim
from app.setup.master import upload_master
from app.setup.upload import add_file, list_files, remove_file, set_ticks
from app.storage.tables import InwardInvoice, InwardRow
from tests.samples import workbooks as samples
from tests.setup.common import TODAY

MARCH = samples.march()
FULL_2B = samples.to_bytes(samples.gstr_2b(MARCH.invoices, MARCH.notes))
REGISTER = samples.to_bytes(samples.register(MARCH.items))


@pytest.fixture
def claim(session, client):
    upload_master(session, client, samples.to_bytes(samples.master(MARCH.master_rows)))
    claim = start_claim(session, client, Month(2025, 3), Month(2025, 3), today=TODAY)
    return set_ticks(session, client, claim.id, final_2b=True, register=True)


@pytest.fixture
def add(session, store, client, claim):
    def add(kind, content):
        return add_file(session, store, client, claim.id, kind, "file.xlsx", content)

    return add


@pytest.fixture
def fill(session, client, claim, add):
    add(FileKind.TWO_B, FULL_2B)
    add(FileKind.REGISTER, REGISTER)
    return lambda: fill_claim(session, client, claim.id)


def shown(session):
    query = (
        select(InwardInvoice, InwardRow)
        .join(InwardRow, InwardRow.invoice_id == InwardInvoice.id)
        .order_by(InwardInvoice.position, InwardRow.position)
        .execution_options(populate_existing=True)
    )
    return [
        (i.number, i.match, r.hsn, r.rate and int(r.rate), r.category, r.value, r.eligible)
        for i, r in session.execute(query)
    ]


FILLED = [
    ("NS/2207", "Exact", "640620", 18, "Inputs", 48200, "Yes"),
    ("NS/2215", "Exact", "640620", 12, "Inputs", 5000, "Yes"),
    ("NS/2215", "Exact", "84804900", 18, "Capital Goods", 5000, "Yes"),
    ("KA/5481", "Loose", "350691", 18, "Inputs", 25000, "Yes"),
    ("HF-118", None, "", 5, "", 8000, ""),
    ("BP/CN/4", None, "", 12, "", 1500, ""),
]


def test_a_whole_month(session, claim, fill):
    fill()
    assert shown(session) == FILLED
    assert claim.needs_filling is False
    first = session.scalar(select(InwardInvoice).where(InwardInvoice.position == 1))
    assert first.sources["number"] == Source.TWO_B


def test_filling_again_gives_the_same(session, fill):
    fill()
    fill()
    assert shown(session) == FILLED


def test_files_must_be_ready(session, client, claim):
    with pytest.raises(NotAllowed):
        fill_claim(session, client, claim.id)


def test_an_exported_claim_is_not_filled_again(session, client, claim, fill):
    fill()
    mark_exported(session, client, claim.id, claim.version)
    with pytest.raises(NotAllowed):
        fill()


def test_uploading_in_another_order_gives_the_same(session, store, client, claim, add):
    halves = [
        (FileKind.REGISTER, samples.to_bytes(samples.register(items)))
        for items in (MARCH.items[2:], MARCH.items[:2])
    ]
    results = []
    for files in (
        [(FileKind.TWO_B, FULL_2B), *halves],
        [*reversed(halves), (FileKind.TWO_B, FULL_2B)],
    ):
        for file in list_files(session, claim):
            remove_file(session, store, client, claim.id, file.id)
        for kind, content in files:
            add(kind, content)
        fill_claim(session, client, claim.id)
        results.append(shown(session))
    assert results[0] == results[1]
    assert sorted(results[0], key=str) == sorted(FILLED, key=str)


def test_types_other_than_regular_are_not_filled(session, client, claim, add):
    sez = replace(MARCH.invoices[0], number="SEZ/1", invoice_type="SEZ supplies with payment")
    add(FileKind.TWO_B, samples.to_bytes(samples.gstr_2b([MARCH.invoices[0], sez])))
    fill_claim(session, client, claim.id)
    assert [row[0] for row in shown(session)] == ["NS/2207"]


def replace_2b(session, store, client, claim, add, invoices):
    old = next(f for f in list_files(session, claim) if f.kind is FileKind.TWO_B)
    remove_file(session, store, client, claim.id, old.id)
    add(FileKind.TWO_B, samples.to_bytes(samples.gstr_2b(invoices, MARCH.notes)))
    assert claim.needs_filling is True


def test_a_new_2b_keeps_what_the_client_changed(session, store, client, claim, add, fill):
    fill()
    invoice = session.scalar(select(InwardInvoice).where(InwardInvoice.number == "HF-118"))
    row = session.scalar(select(InwardRow).where(InwardRow.invoice_id == invoice.id))
    row.hsn, row.sources = "996511", row.sources | {"hsn": Source.TYPED}
    invoice.left_out = True
    # One invoice is gone from the new 2B, and another is new
    new = replace(MARCH.invoices[2], number="KA/9000")
    replace_2b(session, store, client, claim, add, [*MARCH.invoices[1:], new])
    fill()

    found = shown(session)
    assert [row[0] for row in found] == [
        "NS/2215", "NS/2215", "KA/5481", "HF-118", "KA/9000", "BP/CN/4",
    ]  # fmt: skip
    assert found[3][2] == "996511"
    session.refresh(invoice)
    assert invoice.left_out is True
    assert invoice.document_id is not None


def test_choices_are_used_when_filling_again(session, fill):
    fill()
    invoice = session.scalar(select(InwardInvoice).where(InwardInvoice.number == "KA/5481"))
    invoice.match_removed = True
    fill()
    assert shown(session)[3][:3] == ("KA/5481", None, "350691")


def test_the_same_invoice_twice_in_2b_is_two_invoices(session, client, claim, add):
    twice = [MARCH.invoices[0]] * 2
    add(FileKind.TWO_B, samples.to_bytes(samples.gstr_2b(twice)))
    fill_claim(session, client, claim.id)
    assert session.scalar(select(func.count()).select_from(InwardInvoice)) == 2
    assert session.scalar(select(func.sum(InwardRow.value))) == D(96400)
