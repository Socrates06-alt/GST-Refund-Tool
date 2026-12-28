"""The Review screen on a saved claim: editing, undo, saved answers and other claims."""

from dataclasses import replace
from random import Random

import pytest
from sqlalchemy import func, select

from app.core.dates import Month
from app.core.file_kind import FileKind
from app.inward.claim import fill_claim
from app.inward.review import actions
from app.inward.review.change import undo
from app.inward.review.columns import COLUMNS, DETAILS
from app.inward.review.listing import Filter, list_rows, open_review
from app.inward.review.marks import Choice
from app.lists.blocked_credit import BlockedAnswer
from app.setup.blocked_credit import list_answers, save_answer
from app.setup.claims import NotAllowed, mark_exported, start_claim
from app.setup.master import list_master, upload_master
from app.setup.upload import add_file, list_files, remove_file, set_ticks
from app.storage.records import NotFound, Outdated
from app.storage.tables import Change, InwardInvoice
from tests.samples import workbooks as samples
from tests.setup.common import TODAY

BLUEFERN, HARBOUR, NORTHGATE = samples.BLUEFERN, samples.HARBOUR, samples.NORTHGATE
SAMPLE = samples.march()
MARCH = Month(2025, 3)
# Two more from a supplier that isn't in the master, one of them mixed
BOXES = samples.Invoice(BLUEFERN, "BP/1", "05/03/2025", 1000, cgst=60, sgst=60)
MIXED = replace(BOXES, number="BP/2", value=10000, cgst=750, sgst=750)
CAR = replace(BOXES, number="BP/3", value=9000, cgst=1260, sgst=1260)
INVOICES = [*SAMPLE.invoices, BOXES, MIXED, CAR]


class Review:
    """A claim filled and open in the Review screen."""

    def __init__(self, session, store, client, month=MARCH, invoices=INVOICES):
        self.session, self.client, self.store = session, client, store
        self.claim = start_claim(session, client, month, month, today=TODAY)
        name = {3: "March", 2: "February"}[month.month]
        self.period = (name, "2024-25")
        self.upload(invoices)
        register = samples.to_bytes(samples.register(SAMPLE.items))
        add_file(session, store, client, self.claim.id, FileKind.REGISTER, "r.xlsx", register)
        set_ticks(session, client, self.claim.id, final_2b=True, register=True)
        fill_claim(session, client, self.claim.id)

    def upload(self, invoices):
        notes = SAMPLE.notes if self.period[0] == "March" else ()
        book = samples.gstr_2b(invoices, notes, period=self.period)
        args = (self.session, self.store, self.client, self.claim.id)
        add_file(*args, FileKind.TWO_B, "2b.xlsx", samples.to_bytes(book))

    def replace_2b(self, invoices):
        old = next(f for f in list_files(self.session, self.claim) if f.kind is FileKind.TWO_B)
        remove_file(self.session, self.store, self.client, self.claim.id, old.id)
        self.upload(invoices)
        fill_claim(self.session, self.client, self.claim.id)

    def page(self, **options):
        return list_rows(self.session, self.client, self.claim.id, **options)

    def row(self, number, place=0):
        return [r for r in self.page().rows if r.invoice.number == number][place]

    def errors(self, number, place=0):
        return [mark["name"] for mark in self.row(number, place).errors]

    def type(self, number, name, typed, place=0):
        shown = self.row(number, place)
        seen = (shown.invoice if name in DETAILS else shown.row).version
        return actions.change_cell(
            self.session, self.client, self.claim.id, shown.row.id, seen, name, typed
        )

    def add_row(self, number=None):
        below = self.row(number).row.id if number else None
        return actions.add_row(self.session, self.client, self.claim.id, below)

    def leave_out(self, number, out=True):
        invoice = self.row(number).invoice
        return actions.leave_out(
            self.session, self.client, self.claim.id, invoice.id, invoice.version, out=out
        )

    def choose(self, number, choice):
        invoice = self.row(number).invoice
        return actions.choose(
            self.session, self.client, self.claim.id, invoice.id, invoice.version, choice
        )

    def undo(self):
        return undo(self.session, self.client, self.claim.id, self.page().last_change)

    def everything(self):
        """All that's shown, except versions."""
        return [
            (r.serial, r.status, r.more, r.errors, r.notes, r.invoice.id, r.row.id,
             r.invoice.left_out, r.row.unreadable, r.invoice.unreadable, r.row.sources,
             r.invoice.sources, r.row.added,
             *(getattr(r.row if hasattr(r.row, name) else r.invoice, name) for name in COLUMNS))
            for r in self.page().rows
        ]  # fmt: skip

    def lists(self):
        rows = [(e.gstin, e.hsn, e.category) for e, _ in list_master(self.session, self.client)]
        return rows, [(a.hsn, a.answer) for a in list_answers(self.session, self.client)]


@pytest.fixture
def review(session, store, client):
    upload_master(session, client, samples.to_bytes(samples.master(SAMPLE.master_rows)))
    return Review(session, store, client)


# --- Showing ------------------------------------------------------------------------------


def test_the_sheet(review):
    page = review.page()
    assert [(r.serial, r.invoice.number, r.status, r.more) for r in page.rows] == [
        (1, "NS/2207", "Ready", 0),
        (2, "NS/2215", "Ready", 0),
        (3, "NS/2215", "Ready", 0),
        (4, "KA/5481", "Ready", 0),
        (5, "HF-118", "HSN missing", 0),
        (6, "BP/1", "HSN missing", 0),
        (7, "BP/2", "HSN missing", 1),
        (8, "BP/3", "HSN missing", 0),
        (9, "BP/CN/4", "HSN missing", 0),
    ]
    assert page.counts == {Filter.ALL: 9, Filter.ERRORS: 5, Filter.READY: 4}
    assert page.last_change is None


def test_filter_search_and_pages(review):
    found = review.page(only=Filter.ERRORS, start=1, limit=2)
    assert ([r.serial for r in found.rows], found.found) == ([6, 7], 5)
    assert [r.serial for r in review.page(search="harbour").rows] == [5]
    assert [r.serial for r in review.page(search="8480").rows] == [3]
    assert review.page(search="100%").rows == []


def test_errors_clear_one_by_one(review):
    assert review.errors("BP/2") == ["HSN missing", "Unusual rate 15%"]
    review.type("BP/2", "hsn", "4819")
    assert review.errors("BP/2") == ["Unusual rate 15%", "Category missing"]
    review.type("BP/2", "category", "Inputs")
    assert (review.row("BP/2").status, review.row("BP/2").more) == ("Unusual rate 15%", 0)
    review.type("BP/2", "rate", "15")
    assert review.row("BP/2").status == "Ready"


def test_leaving_out(review):
    review.leave_out("HF-118")
    shown = review.row("HF-118")
    assert (shown.status, shown.choices) == ("Left out", (Choice.BRING_BACK,))
    assert review.page().counts == {Filter.ALL: 9, Filter.ERRORS: 4, Filter.READY: 4}
    with pytest.raises(NotAllowed):
        review.leave_out("HF-118")
    review.leave_out("HF-118", out=False)
    assert review.row("HF-118").status == "HSN missing"


# --- Adding rows --------------------------------------------------------------------------


def test_a_row_added_below_another(review):
    review.add_row("NS/2207")
    assert [r.serial for r in review.page().rows if r.invoice.number == "NS/2215"] == [3, 4]
    added = review.row("NS/2207", 1)
    assert (added.serial, added.choices) == (2, (Choice.REMOVE_ROW,))
    assert added.invoice.gstin == NORTHGATE[1]
    actions.remove_row(
        review.session, review.client, review.claim.id, added.row.id, added.row.version
    )
    assert len(review.page().rows) == 9
    first = review.row("NS/2207").row
    with pytest.raises(NotAllowed):
        actions.remove_row(review.session, review.client, review.claim.id, first.id, first.version)


def test_a_blank_row_joins_its_invoice(review):
    review.add_row()
    assert review.errors("") == ["GSTIN missing", "Number missing"]
    for name, typed in (("hsn", "4819"), ("rate", 12), ("value", 5000), ("gstin", BLUEFERN[1])):
        review.type("", name, typed)
    assert review.errors("") == ["Number missing"]
    review.type("", "number", "bp/2")
    assert review.page().rows[-1].invoice.number == "BP/CN/4"
    row = review.row("BP/2", 1).row
    assert (row.added, row.value, row.cgst, row.eligible) == (True, 5000, 300, "Yes")
    assert "Doesn't add up to 2B" in review.errors("BP/2")


def test_an_invoice_not_in_2b_stays_an_error(review):
    review.add_row()
    review.type("", "gstin", BLUEFERN[1])
    review.type("", "number", "BP/77")
    for name, typed in (("hsn", "4819"), ("rate", 12), ("value", 5000), ("category", "Inputs"),
                        ("cgst", 300), ("blocked", "No"), ("eligible", "Yes")):  # fmt: skip
        review.type("BP/77", name, typed)
        assert review.errors("BP/77") == ["Not in 2B"]
    assert (BLUEFERN[1], "4819", "Inputs") not in review.lists()[0]


def test_an_added_row_stays_after_a_new_2b_and_joins_if_it_can(review):
    review.add_row()
    review.type("", "gstin", BLUEFERN[1])
    review.type("", "number", "BP/77")
    review.replace_2b(INVOICES[:-1])
    assert review.page().rows[-1].invoice.number == "BP/77"
    review.replace_2b([*INVOICES, replace(BOXES, number="BP/77")])
    assert len([r for r in review.page().rows if r.invoice.number == "BP/77"]) == 2
    assert "Not in 2B" not in review.errors("BP/77")


def test_a_register_row_can_go_only_if_the_invoice_does_not_add_up(review):
    args = (review.session, review.client, review.claim.id)
    second = review.row("NS/2215", 1).row
    with pytest.raises(NotAllowed):
        actions.remove_row(*args, second.id, second.version)
    review.type("NS/2215", "value", 10000)
    second = review.row("NS/2215", 1)
    assert second.errors[-1]["choices"] == [Choice.REMOVE_ROW]
    actions.remove_row(*args, second.row.id, second.row.version)
    assert len(review.page().rows) == 8


# --- Saved answers ------------------------------------------------------------------------


def test_one_category_clears_every_row_of_that_supplier_and_hsn(review):
    review.type("BP/1", "hsn", "4819")
    assert review.lists()[0].count((BLUEFERN[1], "4819", "")) == 0  # it waits for the category
    review.type("BP/2", "hsn", "4819")
    review.type("BP/3", "hsn", "4820")
    result = review.type("BP/1", "category", "Inputs")
    assert (result.saved_in, result.also_filled) == (["master"], 1)
    assert review.row("BP/2").row.category == "Inputs"
    assert review.row("BP/3").row.category == ""
    assert (BLUEFERN[1], "4819", "Inputs") in review.lists()[0]


def test_changing_one_row_does_not_change_the_master(review):
    before = review.lists()
    result = review.type("NS/2207", "category", "Capital Goods")
    assert result.saved_in == []
    assert review.lists() == before


def test_a_wrong_entry_is_not_saved(review):
    before = review.lists()
    review.type("BP/1", "hsn", "4819")
    review.type("BP/1", "category", "Input Services")
    assert review.errors("BP/1") == ["Wrong category"]
    assert review.lists() == before


def test_a_new_hsn_may_give_other_rows_a_choice(review):
    """Rows not touched get "Choose the HSN" as soon as the supplier has two."""
    for number, hsn in (("BP/1", "4819"), ("BP/3", "4820")):
        review.type(number, "hsn", hsn)
        review.type(number, "category", "Inputs")
    assert review.errors("BP/2")[0] == "Choose the HSN"
    assert review.row("BP/2").errors[0]["options"] == ["4819", "4820"]
    review.undo()
    assert review.errors("BP/2")[0] == "HSN missing"


def test_17_5_answers(review):
    for number in ("BP/1", "BP/3"):
        review.type(number, "hsn", "8703")
        assert "17(5) not answered" in review.errors(number)
    result = review.type("BP/3", "blocked", "Partially")
    assert (result.saved_in, result.also_filled) == (["17(5) list"], 1)
    assert review.lists()[1] == [("8703", BlockedAnswer.PARTIALLY)]
    other = review.row("BP/1").row
    assert (other.blocked, other.eligible, other.eligible_itc) == ("Partially", "Partially", None)
    # Another answer on one row changes only that row
    review.type("BP/1", "blocked", "Yes")
    assert review.lists()[1] == [("8703", BlockedAnswer.PARTIALLY)]
    assert review.row("BP/3").row.blocked == "Partially"
    # Not on the built-in list, so nothing is saved
    review.type("NS/2207", "blocked", "Yes")
    assert len(review.lists()[1]) == 1


def test_next_month_uses_the_saved_answers(review, session, store, client):
    review.type("BP/3", "hsn", "8703")
    review.type("BP/3", "category", "Capital Goods")
    review.type("BP/3", "blocked", "Yes")
    later = replace(CAR, number="BP/90", date="10/02/2025")
    february = Review(session, store, client, Month(2025, 2), [later])
    row = february.row("BP/90")
    assert (row.status, row.row.category, row.row.blocked) == ("Ready", "Capital Goods", "Yes")


# --- Same invoice twice -------------------------------------------------------------------


def test_correcting_a_repeated_number_clears_both(review):
    review.type("BP/1", "number", "bp/2")
    [first, second] = [r for r in review.page().rows if r.invoice.number.upper() == "BP/2"]
    assert first.errors[-1]["line"] == "It's also in row 7. Leave one out"
    assert second.errors[-1]["line"] == "It's also in row 6. Leave one out"
    # The row number follows when rows are added above
    review.add_row("NS/2207")
    assert review.row("BP/2").errors[-1]["line"] == "It's also in row 7. Leave one out"
    review.type("bp/2", "number", "BP/1")
    for number in ("BP/1", "BP/2"):
        assert "Same invoice twice" not in review.errors(number)


def test_leaving_one_out_clears_the_other(review):
    review.type("BP/1", "number", "BP/3")
    invoice = review.row("BP/3").invoice
    actions.leave_out(
        review.session, review.client, review.claim.id, invoice.id, invoice.version, out=True
    )
    assert "Same invoice twice" not in review.errors("BP/3", 1)


def test_the_same_invoice_in_another_claim(session, store, client):
    invoices = [replace(one, date="10/02/2025") for one in (INVOICES[0], BOXES)]
    february = Review(session, store, client, Month(2025, 2), invoices)
    march = Review(session, store, client)
    line = "It's in the claim for February 2025. Leave it out"
    assert march.row("NS/2207").errors[-1]["line"] == line
    february.leave_out("NS/2207")
    open_review(session, client, march.claim.id)
    assert "Same invoice twice" not in march.errors("NS/2207")
    mark_exported(session, client, february.claim.id, february.claim.version)
    open_review(session, client, march.claim.id)
    assert "Same invoice twice" in march.errors("BP/1")


# --- Choices ------------------------------------------------------------------------------


def test_only_offered_choices_are_taken(review):
    with pytest.raises(NotAllowed):
        review.choose("NS/2207", Choice.USE_2B)
    review.type("NS/2207", "value", 1)
    review.type("NS/2207", "date", "05-03-2025")
    review.choose("NS/2207", Choice.USE_2B)
    review.choose("NS/2207", Choice.PUT_BACK_DETAILS)
    assert (review.row("NS/2207").status, review.row("NS/2207").row.value) == ("Ready", 48200)
    with pytest.raises(NotAllowed):
        review.choose("NS/2207", Choice.ADD_ROW)


# --- Undo, and two people -----------------------------------------------------------------


def test_undo_takes_back_the_saved_answer_and_what_it_filled(review):
    first, lists = review.everything(), review.lists()
    for number in ("BP/1", "BP/2"):
        review.type(number, "hsn", "8703")
    review.type("BP/1", "category", "Capital Goods")
    review.type("BP/1", "blocked", "No")
    assert review.lists() != lists
    for _ in range(4):
        review.undo()
    assert review.everything() == first
    assert review.lists() == lists
    assert review.page().last_change is None


def test_undo_of_a_new_supplier_in_the_master(review):
    """That supplier's other rows were given a suggestion, which goes too."""
    review.type("BP/1", "hsn", "996511")
    before = review.everything()
    result = review.type("BP/1", "gstin", HARBOUR[1])
    assert result.saved_in == ["master"]
    assert review.row("HF-118").errors[0]["options"] == ["996511"]
    review.undo()
    assert review.everything() == before


def test_undo_keeps_an_answer_changed_since(review, session, client):
    review.type("BP/1", "hsn", "8703")
    review.type("BP/1", "blocked", "No")
    [answer] = list_answers(session, client)
    save_answer(session, client, "8703", BlockedAnswer.YES, change=(answer.id, answer.version))
    review.undo()
    assert review.lists()[1] == [("8703", BlockedAnswer.YES)]


def random_change(review, random):
    """Any change a client could make, right or wrong."""
    shown = random.choice(review.page().rows)
    number = shown.invoice.number
    kind = random.randrange(10)
    if kind == 0:
        return actions.add_row(review.session, review.client, review.claim.id,
                               random.choice([None, shown.row.id]))  # fmt: skip
    if kind == 1:
        return review.leave_out(number, out=not shown.invoice.left_out)
    if kind == 2:
        return actions.remove_row(
            review.session, review.client, review.claim.id, shown.row.id, shown.row.version
        )
    offered = [c for mark in (*shown.errors, *shown.notes) for c in mark.get("choices", ())]
    if kind == 3 and offered:
        return review.choose(number, offered[0])
    name, typed = random.choice([
        ("gstin", BLUEFERN[1]), ("gstin", NORTHGATE[1]), ("gstin", ""), ("number", "BP/1"),
        ("number", "BP/2"), ("number", "NS/2215"), ("date", "x"), ("date", "05-03-2025"),
        ("name", "Someone"), ("hsn", "8703"), ("hsn", "4819"), ("hsn", "996511"), ("hsn", ""),
        ("rate", 12), ("rate", 18), ("rate", "x"), ("category", "Inputs"),
        ("category", "Capital Goods"), ("category", ""), ("value", 5000), ("value", ""),
        ("cgst", 300), ("sgst", 300), ("igst", 5), ("cess", 7), ("total_tax", 9),
        ("blocked", "Yes"), ("blocked", "No"), ("blocked", "Partially"), ("eligible", "Yes"),
        ("eligible_itc", 50), ("return_period", "x"), ("document_type", "Debit Note"),
    ])  # fmt: skip
    seen = (shown.invoice if name in DETAILS else shown.row).version
    return actions.change_cell(
        review.session, review.client, review.claim.id, shown.row.id, seen, name, typed
    )


@pytest.mark.parametrize("seed", range(4))
def test_any_changes(review, seed):
    """After each, checking only what it touched gives the same as checking everything.

    Undoing all of them gives back exactly the first sheet and lists.
    """
    random, steps = Random(seed), [(review.everything(), review.lists())]
    while len(steps) < 30:
        try:
            changed = random_change(review, random)
        except NotAllowed:
            continue
        if changed is None:
            continue
        now = review.everything()
        open_review(review.session, review.client, review.claim.id)
        assert review.everything() == now
        steps.append((now, review.lists()))
    for expected in steps[-2::-1]:
        review.undo()
        assert (review.everything(), review.lists()) == expected
    assert review.session.scalar(select(func.count()).select_from(Change)) == 0


def test_two_people_at_once(review):
    shown = review.row("BP/1")
    row, seen = shown.row.id, shown.row.version
    invoice, seen_invoice = shown.invoice.id, shown.invoice.version
    args = (review.session, review.client, review.claim.id)
    actions.change_cell(*args, row, seen, "hsn", "4819")
    with pytest.raises(Outdated):
        actions.change_cell(*args, row, seen, "hsn", "4820")
    actions.change_cell(*args, row, seen_invoice, "name", "Bluefern")
    with pytest.raises(Outdated):
        actions.leave_out(*args, invoice, seen_invoice, out=True)
    last = review.page().last_change
    review.type("BP/3", "hsn", "4819")
    with pytest.raises(Outdated):
        undo(*args, last)


def test_another_clients_claim_is_not_found(review, other_client):
    shown = review.row("BP/1")
    with pytest.raises(NotFound):
        actions.change_cell(
            review.session, other_client, review.claim.id, shown.row.id, 1, "hsn", "1"
        )
    other = start_claim(review.session, other_client, Month(2025, 3), Month(2025, 3), today=TODAY)
    other.needs_filling = False
    review.session.flush()
    args = (review.session, other_client, other.id)
    with pytest.raises(NotFound):
        actions.change_cell(*args, shown.row.id, shown.row.version, "hsn", "4819")
    with pytest.raises(NotFound):
        actions.leave_out(*args, shown.invoice.id, shown.invoice.version, out=True)


def test_only_a_filled_draft_can_be_edited(review):
    review.claim.needs_filling = True
    review.session.flush()
    with pytest.raises(NotAllowed):
        review.add_row()
    review.claim.needs_filling = False
    review.session.flush()
    mark_exported(review.session, review.client, review.claim.id, review.claim.version)
    with pytest.raises(NotAllowed):
        review.add_row()


def test_filling_again_ends_undo_but_keeps_the_changes(review):
    review.type("BP/1", "hsn", "4819")
    review.leave_out("BP/3")
    review.replace_2b([*INVOICES, replace(BOXES, number="BP/9")])
    assert review.page().last_change is None
    assert review.row("BP/1").row.hsn == "4819"
    assert review.row("BP/3").status == "Left out"
    assert review.session.scalar(select(func.count()).select_from(InwardInvoice)) == 9


def test_a_blank_added_row_is_kept_after_a_new_2b(review):
    review.add_row("BP/1")
    review.replace_2b([*INVOICES, replace(BOXES, number="BP/9")])
    assert review.row("BP/1", 1).row.added


def test_undo_brings_the_error_back_on_both(review):
    review.type("BP/1", "number", "BP/3")
    review.type("BP/3", "number", "BP/1")
    assert "Same invoice twice" not in review.errors("BP/3")
    review.undo()
    assert "Same invoice twice" in review.errors("BP/3")
    assert "Same invoice twice" in review.errors("BP/3", 1)


def test_the_same_invoice_of_another_client_is_no_error(review, session, client, other_client):
    """Two clients can't really have it, but one must never see anything of the other."""
    theirs = start_claim(session, other_client, MARCH, MARCH, today=TODAY)
    invoice = session.get(InwardInvoice, review.row("BP/1").invoice.id)
    copied = {c.name: getattr(invoice, c.name) for c in InwardInvoice.__table__.columns}
    del copied["id"]
    session.add(InwardInvoice(**copied | {"claim_id": theirs.id, "document_id": None}))
    session.flush()
    open_review(session, client, review.claim.id)
    assert "Same invoice twice" not in review.errors("BP/1")


def test_undo_clears_the_error_on_the_other(review):
    review.type("BP/1", "number", "BP/3")
    review.undo()
    assert "Same invoice twice" not in review.errors("BP/3")
