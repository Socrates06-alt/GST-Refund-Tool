"""Opening the review checks the rows again only if something has changed since."""

from dataclasses import replace
from datetime import date

import pytest
from sqlalchemy import update

from app.core.dates import Month
from app.inward.review.side import INWARD
from app.lists.blocked_credit import BlockedAnswer
from app.outward.review.side import OUTWARD
from app.readers.master import MasterRow
from app.review import last_check
from app.review.last_check import check_all, check_if_changed
from app.setup.blocked_credit import list_answers, remove_answer, save_answer
from app.setup.claims import remove_claim
from app.setup.items import list_items, remove_item, save_item
from app.setup.master import add_to_master, change_master, list_master, remove_from_master
from app.storage.tables import InwardInvoice, InwardRow, OutwardInvoice
from tests.inward.review import BLUEFERN, BOXES, SAMPLE, Review

TODAY = date(2026, 1, 5)
ENTRY = MasterRow(BLUEFERN, "Bluefern Packaging", "4819", "Inputs")
SIDES = (INWARD, OUTWARD)


class Opened:
    """A claim of March beside one of February, and how often each side of it was checked."""

    def __init__(self, session, store, client):
        self.session, self.store, self.client = session, store, client
        february = [replace(one, date="10/02/2025") for one in (SAMPLE.invoices[0], BOXES)]
        self.february = Review(session, store, client, Month(2025, 2), february)
        add_to_master(session, client, ENTRY)
        save_answer(session, client, "8703", BlockedAnswer.YES, "Car")
        save_item(session, client, "Sandal C", "640299")
        self.march = Review(session, store, client)
        for side in SIDES:
            self.open(side)

    def open(self, side, today=TODAY, meanwhile=lambda: None) -> int:
        times = []

        def recheck(*args, **more):
            times.append(1)
            side.recheck(*args, **more)
            meanwhile()

        check_if_changed(
            self.session, replace(side, recheck=recheck), self.client, self.march.claim, today=today
        )
        return len(times)

    def marks(self):
        self.session.expire_all()
        return [(r.row.id, r.errors, r.notes) for r in self.march.page().rows]


@pytest.fixture
def opened(session, store, client):
    return Opened(session, store, client)


def test_not_checked_again_if_nothing_changed(opened):
    for side in SIDES:
        assert [opened.open(side) for _ in range(3)] == [0, 0, 0]


def master(it):
    return next(entry for entry, _ in list_master(it.session, it.client) if entry.hsn == "4819")


def change_entry(it):
    entry = master(it)
    wanted = replace(ENTRY, category="Capital Goods")
    change_master(it.session, it.client, entry.id, entry.version, wanted)


def remove_first(listed, remove):
    def act(it):
        one = listed(it.session, it.client)[0]
        remove(it.session, it.client, one.id, one.version)

    return act


def february_out(it):
    """Of both sides."""
    for invoices in (InwardInvoice, OutwardInvoice):
        which = invoices.claim_id == it.february.claim.id
        it.session.execute(update(invoices).where(which).values(left_out=True))


CHANGES = {
    "a master row added": lambda it: add_to_master(
        it.session, it.client, replace(ENTRY, hsn="4820")
    ),
    "a master row changed": change_entry,
    "a master row removed": lambda it: remove_from_master(
        it.session, it.client, master(it).id, master(it).version
    ),
    "a 17(5) answer saved": lambda it: save_answer(
        it.session, it.client, "9963", BlockedAnswer.YES, "Hotel"
    ),
    "a 17(5) answer removed": remove_first(list_answers, remove_answer),
    "an item saved": lambda it: save_item(it.session, it.client, "Belt", "4203"),
    "an item removed": remove_first(list_items, remove_item),
    "another claim's invoices left out": february_out,
    "another claim removed": lambda it: remove_claim(
        it.session, it.store, it.client, it.february.claim.id, it.february.claim.version
    ),
    "the client's GSTIN": lambda it: setattr(it.client, "gstin", "32AAAAB0001A1Z3"),
}


@pytest.mark.parametrize("side", SIDES, ids=lambda side: side.name)
@pytest.mark.parametrize("change", CHANGES)
def test_checked_again_once_after_a_change(opened, change, side):
    CHANGES[change](opened)
    opened.session.flush()
    of_lists = {"master": INWARD, "17(5)": INWARD, "item": OUTWARD}
    matters = all(side is its for name, its in of_lists.items() if name in change)
    assert [opened.open(side), opened.open(side)] == [int(matters), 0]
    shown = opened.marks()
    check_all(opened.session, side, opened.client, opened.march.claim, today=TODAY)
    assert opened.marks() == shown


def test_checked_again_after_a_row_is_changed_or_undone(opened):
    march = opened.march
    for act in (
        lambda: march.type("NS/2207", "value", 100),
        march.undo,
        lambda: march.add_row("NS/2207"),
        march.undo,
        lambda: march.leave_out("NS/2207"),
    ):
        act()
        assert [opened.open(INWARD), opened.open(INWARD)] == [1, 0]
        assert opened.open(OUTWARD) == 0  # nothing of that side has changed


def test_checked_again_on_another_day_and_by_other_rules(opened, monkeypatch):
    assert opened.open(INWARD, today=date(2026, 1, 6)) == 1
    assert opened.open(INWARD, today=date(2026, 1, 6)) == 0
    monkeypatch.setattr(last_check, "_RULES", "those of a new release")
    assert opened.open(INWARD, today=date(2026, 1, 6)) == 1


def test_errors_that_arent_from_the_last_check_are_replaced(opened):
    right = opened.marks()
    for wrong in ([], [{"name": "An old error", "line": "Ignore it", "field": "hsn"}]):
        opened.session.execute(update(InwardRow).values(errors=wrong))
        assert opened.marks() != right
        assert opened.open(INWARD) == 1
        assert opened.marks() == right


def test_a_change_made_while_checking_is_checked_the_next_time(opened):
    opened.march.type("NS/2207", "value", 100)
    added = iter([replace(ENTRY, hsn="4820")])

    def meanwhile():
        for entry in added:
            add_to_master(opened.session, opened.client, entry)

    assert opened.open(INWARD, meanwhile=meanwhile) == 1
    assert [opened.open(INWARD), opened.open(INWARD)] == [1, 0]


def test_filling_again_needs_no_second_check(opened):
    opened.march.replace_2b([*SAMPLE.invoices, BOXES])
    check_all(opened.session, INWARD, opened.client, opened.march.claim, today=TODAY)
    assert opened.open(INWARD) == 0
