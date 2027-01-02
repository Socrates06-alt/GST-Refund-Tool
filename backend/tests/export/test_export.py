"""The summary and the JSON of a saved claim."""

from dataclasses import fields, replace
from datetime import date
from decimal import Decimal as D
from random import Random

import pytest
from sqlalchemy import select

from app.core.file_kind import FileKind
from app.core.finding import Refused
from app.core.money import write_amount
from app.export import claim as export
from app.export.reversals import FIELDS, read_reversals
from app.export.summary import Totals
from app.inward.claim import fill_claim as fill_inward
from app.inward.from_2b import is_covered
from app.inward.review import actions
from app.inward.review.side import INWARD
from app.outward.claim import fill_claim as fill_outward
from app.review.listing import Filter
from app.review.marks import Choice
from app.setup.claims import NotAllowed, open_again, remove_claim, start_claim
from app.setup.master import upload_master
from app.setup.upload import add_file, list_files, set_ticks
from app.setup.uploaded_rows import list_documents
from app.storage.file_store import finish_files, undo_files
from app.storage.records import NotFound, Outdated
from app.storage.tables import ClaimStatus, ExportedFile
from tests.export import utility
from tests.inward.review import INVOICES, SAMPLE, Review, random_change
from tests.samples import workbooks as samples
from tests.setup.common import TODAY, add_outward

NO_REVERSALS = read_reversals(dict.fromkeys(FIELDS, "0"))
BLUEFERN, NORTHGATE, KESTREL = samples.BLUEFERN, samples.NORTHGATE, samples.KESTREL


def fill_claim(session, client, claim_id):
    fill_inward(session, client, claim_id)
    fill_outward(session, client, claim_id)


@pytest.fixture
def open_review(session, store, client):
    upload_master(session, client, samples.to_bytes(samples.master(SAMPLE.master_rows)))
    return Review(session, store, client)


@pytest.fixture
def review(open_review):
    """Everything corrected, without changing anything 2B has."""
    review = open_review
    review.type("HF-118", "hsn", "996511")
    for number in ("BP/1", "BP/CN/4"):
        review.type(number, "hsn", "4819")
        review.type(number, "category", "Inputs")
    review.type("BP/2", "hsn", "4819")
    review.type("BP/2", "rate", "15")
    review.type("BP/3", "hsn", "4820")
    review.type("BP/3", "category", "Inputs")
    assert [(r.invoice.number, r.errors) for r in review.page(only=Filter.ERRORS).rows] == []
    return review


def whole_summary(review):
    args = review.session, review.client, review.claim.id
    return export.show_summary(*args, today=TODAY)


def summary(review):
    return whole_summary(review).inward


def create(review, reversals=NO_REVERSALS, seen=None):
    return export.create_files(
        review.session, review.store, review.client, review.claim.id,
        seen or review.claim.version, reversals, today=TODAY,
    )  # fmt: skip


def content(review, file):
    _, found = export.read_exported(
        review.session, review.store, review.client, review.claim.id, file.id
    )
    return found


def refusal(action, *args):
    with pytest.raises(Refused) as refused:
        action(*args)
    return [(finding.name, finding.line) for finding in refused.value.findings]


# --- Totals -------------------------------------------------------------------------------


def test_an_unchanged_claim_equals_2b(review):
    found = summary(review)
    signed = [(1, i) for i in INVOICES] + [(-1, n) for n in SAMPLE.notes]
    in_2b = [sum(D(str(getattr(one, name))) * sign for sign, one in signed)
             for name in ("value", "igst", "cgst", "sgst", "cess")]  # fmt: skip
    assert found.in_1a == found.in_2b == Totals(*in_2b, sum(in_2b[1:]))
    assert found.changed_total == found.left_out_total == Totals()
    assert found.values_changed == found.left_out == []
    assert found.eligible_itc == found.in_1a.total_tax
    assert (found.invoices, found.rows) == (len(INVOICES) + 1, len(INVOICES) + 2)


def test_left_out_and_corrected(review):
    review.type("BP/1", "value", "1000.50")
    review.type("BP/1", "name", "Bluefern")
    review.leave_out("BP/CN/4")
    found = summary(review)
    assert found.changed_total == Totals(value=D("0.50"))
    assert found.left_out_total == Totals(
        D(-1500), cgst=D(-90), sgst=D(-90), total_tax=D(-180)
    )  # fmt: skip
    assert found.in_1a.value == found.in_2b.value + D(1500) + D("0.50")
    [out] = found.left_out
    assert (out.about.number, out.value, out.tax) == ("BP/CN/4", D(1500), D(180))
    assert [(c.about.number, c.column, c.old, c.new) for c in found.values_changed] == [
        ("BP/1", "Name of Supplier", "Bluefern Packaging", "Bluefern"),
        ("BP/1", "Taxable Value", "1,000.00", "1,000.50"),
    ]


# --- Before the summary -------------------------------------------------------------------


def test_errors_still_open(open_review):
    shown = whole_summary(open_review)
    assert (shown.to_correct.inward, shown.to_correct.outward) == (5, 0)
    assert shown.inward is None
    assert shown.outward is not None  # the side that's right has its totals
    assert refusal(create, open_review) == [("Errors still open", "Correct 5 rows in Review")]
    assert open_review.claim.status is ClaimStatus.DRAFT


def test_the_last_check_finds_what_changed_outside_the_claim(review):
    entry = review.row("BP/1").invoice
    entry.number = "BP/2"  # as if it was changed in some other way
    review.session.flush()
    assert whole_summary(review).to_correct.inward == 2
    assert refusal(create, review) == [("Errors still open", "Correct 2 rows in Review")]


def test_one_row(review):
    review.type("BP/1", "rate", "")
    assert refusal(create, review)[0][1] == "Correct 1 row in Review"


def test_nothing_to_export(review):
    for number in {row.invoice.number for row in review.page().rows}:
        review.leave_out(number)
    assert refusal(create, review) == [("Nothing to export", "Every inward invoice was left out")]


def test_an_empty_2b(session, store, client):
    review = object.__new__(Review)
    review.session, review.store, review.client = session, store, client
    review.claim = start_claim(session, client)
    book = samples.to_bytes(samples.gstr_2b())
    add_file(session, store, client, review.claim.id, "2b.xlsx", book)
    add_outward(session, store, client, review.claim.id)
    set_ticks(session, client, review.claim.id, final_2b=True, register=True)
    fill_claim(session, client, review.claim.id)
    assert refusal(summary, review) == [("Nothing to export", "The 2B has no invoices")]


def test_the_files_are_checked_again(review):
    set_ticks(review.session, review.client, review.claim.id, final_2b=False, register=True)
    line = "Tick it, or upload the final 2B"
    assert refusal(summary, review) == [("Final 2B not ticked", line)]


def test_the_time_limit_can_pass_meanwhile(review):
    with pytest.raises(Refused, match="Time limit over"):
        export.show_summary(
            review.session, review.client, review.claim.id, today=date(2027, 4, 21)
        )  # fmt: skip


def test_new_files_must_be_filled_first(review):
    review.claim.needs_filling = True
    with pytest.raises(NotAllowed):
        summary(review)


# --- The lists ----------------------------------------------------------------------------


@pytest.fixture
def lists(session, store, client):
    """One month with something for every list."""
    box = samples.Invoice(BLUEFERN, "BP/1", "05/03/2025", 1000, cgst=60, sgst=60)
    note = replace(SAMPLE.notes[0], value=10000, cgst=900, sgst=900, reduced="Yes",
                   reduction=(0, 500, 500, 0))  # fmt: skip
    slash = ('A/B "BOX" & SONS', BLUEFERN[1])
    invoices = [
        box,
        replace(box, number="BP/2", date="06/03/2025"),
        replace(box, supplier=slash, number="BP/3", date="28/02/2025"),
        replace(box, number="SEZ/1", invoice_type="SEZ supplies with payment"),
        replace(box, supplier=NORTHGATE, number="NS/1", value=10000, cgst=900, sgst=900),
    ]
    not_reduced = replace(SAMPLE.notes[0], number="BP/CN/5", reduced="No")
    book = samples.gstr_2b(invoices, [note, not_reduced])
    samples.add_amendments(book, [("BP/2", "06/03/2025", BLUEFERN), ("X/1", "01/01/2025", KESTREL)])
    item = samples.Item(BLUEFERN, "BP/1", "05/03/2025", "BOX", "4819", 1000, 12)
    items = [
        item,
        replace(item, name="Cartons"),  # entered again
        replace(item, number="77", date="06/03/2025"),  # a close match
        replace(item, supplier=NORTHGATE, number="NS/1", amount=6000, rate=12, hsn="640620"),
        replace(item, supplier=NORTHGATE, number="NS/1", amount=4000, rate=5, hsn="640610"),
        replace(item, supplier=KESTREL, number="K/9", amount=100, rate=18, igst=True),
        replace(item, supplier=("Tea shop", ""), number="5", amount=50, rate=5),
        replace(item, supplier=KESTREL, number="K/10", amount=20, rate=18),
    ]  # fmt: skip
    rows = [
        (BLUEFERN, 4819, "Inputs"),
        (NORTHGATE, 640620, "Inputs"),
        (NORTHGATE, 640610, "Inputs"),
    ]
    upload_master(session, client, samples.to_bytes(samples.master(rows)))
    register = samples.register(items)
    register.active["O10"] = "a lot"  # the amount of K/10
    review = object.__new__(Review)
    review.session, review.store, review.client = session, store, client
    review.claim = start_claim(session, client)
    for name, file in (("2b.xlsx", book), ("register.xlsx", register)):
        add_file(session, store, client, review.claim.id, name, samples.to_bytes(file))
    add_outward(session, store, client, review.claim.id)
    set_ticks(session, client, review.claim.id, final_2b=True, register=True)
    fill_claim(session, client, review.claim.id)
    assert review.page(only=Filter.ERRORS).rows == []
    return review


def leave_out(review, invoice):
    """By its id, as two can have the same number by now."""
    args = (review.session, review.client, review.claim.id, invoice.id, invoice.version)
    actions.leave_out(*args, out=True)


def numbers(found):
    return [one.about.number for one in found]


def test_every_list(lists):
    found = summary(lists)
    assert [(r.about.number, r.old, r.new) for r in found.rates_changed] == [
        ("NS/1", "5%, 12%", "18%")
    ]
    assert [(c.about.number, c.register_number) for c in found.close_matches] == [("BP/2", "77")]
    assert [(r.about.number, r.times) for r in found.repeats_removed] == [("BP/1", 2)]
    # The tool itself takes out what the utility doesn't allow in a name
    assert [(c.about.number, c.old, c.new) for c in found.values_changed] == [
        ("BP/3", 'A/B "BOX" & SONS', "AB BOX & SONS")
    ]
    assert [(o.party, o.number, o.value, o.tax) for o in found.only_in_register] == [
        (KESTREL[0], "K/9", D(100), D(18)),
        (KESTREL[0], "K/10", D(0), D("3.60")),
        ("Tea shop", "5", D(50), D("2.50")),
    ]
    assert found.has_register
    assert found.dates_not_covered == [date(2025, 2, 28), date(2025, 3, 25)]
    assert [(o.month, o.sheet, o.kind, o.count) for o in found.other_rows] == [
        ("March 2025", "B2BA", "", 2),
        ("March 2025", "B2B", "SEZ supplies with payment", 1),
    ]
    assert [(a.about.number, a.sheet) for a in found.amended] == [("BP/2", "B2BA")]
    assert [(s.about.number, s.full_tax, s.used) for s in found.smaller_reductions] == [
        ("BP/CN/4", D(1800), D(1000)),
        ("BP/CN/5", D(180), D(0)),
    ]
    [blank] = found.counted_as_blank
    assert (blank.file, blank.row, blank.column, blank.text) == (
        "register.xlsx", 10, "Amount", "a lot",
    )  # fmt: skip
    assert found.changed_total == Totals()


def test_the_bills_amounts_are_listed(review):
    for name, typed in (("value", 40000), ("cgst", 3600), ("sgst", 3600)):
        review.type("NS/2207", name, typed)
    review.choose("NS/2207", Choice.USE_BILL)
    found = summary(review)
    assert found.changed_total.value == D(-8200)
    assert [(c.column, c.old, c.new) for c in found.values_changed] == [
        ("Taxable Value", "48,200.00", "40,000.00"),
        ("Central Tax", "4,338.00", "3,600.00"),
        ("State/UT Tax", "4,338.00", "3,600.00"),
    ]


def test_an_invoice_left_out_is_only_in_that_list(lists):
    for number in ("NS/1", "BP/2", "BP/3", "BP/CN/4", "BP/CN/5"):
        lists.leave_out(number)
    found = summary(lists)
    assert numbers(found.left_out) == ["BP/2", "BP/3", "NS/1", "BP/CN/4", "BP/CN/5"]
    assert found.rates_changed == found.close_matches == found.values_changed == []
    assert found.smaller_reductions == found.amended == []
    assert len(found.only_in_register) == 3  # it's still in 2B


def test_an_entry_whose_match_was_removed(lists):
    lists.choose("BP/2", Choice.REMOVE_MATCH)
    found = summary(lists)
    assert found.close_matches == []
    assert "77" in [entry.number for entry in found.only_in_register]


def test_no_register(review):
    files = list_files(review.session, review.claim)
    [file] = [file for file in files if file.kind is FileKind.REGISTER]
    review.session.delete(file)
    review.session.flush()
    found = summary(review)
    assert (found.has_register, found.dates_not_covered, found.only_in_register) == (False, [], [])


@pytest.mark.parametrize("seed", range(8))
def test_every_difference_from_2b_is_listed(open_review, seed):
    """After any changes by the client, compared here directly with the saved 2B rows."""
    review, random, done = open_review, Random(seed), 0
    while done < 15:
        try:
            done += random_change(review, random) is not None
        except NotAllowed:
            continue
    for shown in review.page().rows:
        if shown.invoice.identity[0] == "Added":
            review.session.delete(shown.invoice)
    review.session.flush()
    review.session.expire_all()
    INWARD.recheck(review.session, review.client, review.claim, today=TODAY)
    while rows := review.page(only=Filter.ERRORS).rows:
        leave_out(review, rows[0].invoice)
    if not review.page().counts[Filter.READY]:
        assert refusal(summary, review)[0][0] == "Nothing to export"
        return

    found = summary(review)
    listed = {(c.about.number, c.column, c.old, c.new) for c in found.values_changed}
    documents = {d.id: d for d, _ in list_documents(review.session, review.claim) if is_covered(d)}
    difference = D(0)
    for shown in review.page().rows:
        invoice, row = shown.invoice, shown.row
        document = documents[invoice.document_id]
        if invoice.left_out:
            assert invoice.number in numbers(found.left_out)
            continue
        for column, old, new in (
            ("Name of Supplier", document.name, invoice.name),
            ("GSTIN of Supplier", document.gstin, invoice.gstin),
            ("No./B/E No.", document.number, invoice.number),
        ):
            assert old == new or (invoice.number, column, old, new) in listed
        if row.position == 1:
            rows = [r.row for r in review.page().rows if r.invoice.id == invoice.id]
            total = sum(r.value for r in rows)
            sign = -1 if invoice.document_type == "Credit Note" else 1
            difference += sign * (total - document.value)
            old, new = write_amount(document.value), write_amount(total)
            assert old == new or (invoice.number, "Taxable Value", old, new) in listed
    assert found.changed_total.value == difference
    for field in fields(Totals):
        each = [getattr(t, field.name) for t in (
            found.in_2b, found.left_out_total, found.changed_total, found.in_1a)]  # fmt: skip
        assert each[0] - each[1] + each[2] == each[3]
    [file] = create(review)
    assert utility.errors(utility.read(content(review, file)), TODAY) == []


# --- The JSON -----------------------------------------------------------------------------


def test_the_json_is_what_the_utility_would_make(review):
    [file] = create(review)
    assert file.name == f"1A_{samples.CLIENT}_032025.json"
    assert (file.invoices, file.rows) == (11, 14)  # with 3 invoices on the outward side
    assert review.claim.status is ClaimStatus.EXPORTED
    text = content(review, file)
    statement = utility.read(text)
    assert utility.errors(statement, TODAY) == []
    assert text.decode() == utility.written_by_utility(statement)
    [note] = [i for i in statement["stmt01A"] if i.get("idtype") == "Credit Note"]
    assert note["hsn"][0]["txVal"] == 1500  # positive, though it's subtracted in the summary


def test_the_summary_is_still_there_after_exporting(review):
    before = summary(review)
    create(review)
    assert summary(review) == before
    with pytest.raises(NotAllowed):
        create(review)


def test_opened_again_and_exported_again(review):
    [old] = create(review)
    where = review.store._path(old.stored_as)
    open_again(review.session, review.client, review.claim.id, review.claim.version)
    with pytest.raises(NotAllowed):
        content(review, old)  # out of date
    review.leave_out("BP/1")
    [new] = create(review)
    assert export.list_exported(review.session, review.claim) == [new]
    assert new.invoices == old.invoices - 1
    finish_files(review.session)
    assert not where.exists()


def test_several_files(review, monkeypatch):
    monkeypatch.setattr("app.export.json_file.split.__defaults__", (5,))
    files = create(review)
    assert [f.name for f in files] == [
        f"1A_{samples.CLIENT}_032025_{n}of3.json" for n in (1, 2, 3)
    ]  # fmt: skip
    assert sum(f.rows for f in files) == 14


def test_it_stays_a_draft_if_anything_fails(review, monkeypatch):
    finish_files(review.session)  # as if the claim was filled some time ago
    kept = set(review.store.folder.iterdir())
    with pytest.raises(Outdated):
        create(review, seen=99)

    def lose_a_row(invoice):
        entry = made(invoice)
        del entry.values["hsn"][1:]
        return entry

    made = export.as_entry
    monkeypatch.setattr(export, "as_entry", lose_a_row)
    with pytest.raises(RuntimeError, match="fewer"):
        create(review)
    assert review.claim.status is ClaimStatus.DRAFT
    undo_files(review.session)
    assert set(review.store.folder.iterdir()) == kept


def test_removing_the_claim_removes_its_files(review):
    [file] = create(review)
    open_again(review.session, review.client, review.claim.id, review.claim.version)
    where = review.store._path(file.stored_as)
    remove_claim(review.session, review.store, review.client, review.claim.id, review.claim.version)
    assert not review.session.scalars(select(ExportedFile.id)).all()
    finish_files(review.session)
    assert not where.exists()


def test_another_client_cant_see_it(review, other_client):
    [file] = create(review)
    with pytest.raises(NotFound):
        export.read_exported(
            review.session, review.store, other_client, review.claim.id, file.id
        )  # fmt: skip
