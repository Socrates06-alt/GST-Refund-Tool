"""A claim filled and open in the Review screen, for the tests of the review and of the export."""

from dataclasses import replace

from app.core.dates import Month
from app.core.file_kind import FileKind
from app.core.finding import Refused
from app.inward.claim import fill_claim
from app.inward.review import actions
from app.inward.review.change import Work
from app.inward.review.columns import COLUMNS, DETAILS
from app.inward.review.sheet import SheetRow
from app.inward.review.side import INWARD
from app.outward.claim import fill_claim as fill_outward
from app.review.change import undo
from app.review.listing import list_rows
from app.setup.blocked_credit import list_answers
from app.setup.claims import start_claim
from app.setup.master import list_master
from app.setup.upload import add_file, list_files, remove_file, set_ticks
from tests.samples import workbooks as samples
from tests.setup.common import add_outward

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
        self.claim = start_claim(session, client)
        name = {3: "March", 2: "February"}[month.month]
        self.period = (name, "2024-25")
        self.upload(invoices)
        register = samples.to_bytes(samples.register(SAMPLE.items))
        add_file(session, store, client, self.claim.id, "r.xlsx", register)
        add_outward(session, store, client, self.claim.id, month)
        set_ticks(session, client, self.claim.id, final_2b=True, register=True)
        fill_claim(session, client, self.claim.id)
        fill_outward(session, client, self.claim.id)

    def upload(self, invoices):
        notes = SAMPLE.notes if self.period[0] == "March" else ()
        book = samples.gstr_2b(invoices, notes, period=self.period)
        args = (self.session, self.store, self.client, self.claim.id)
        add_file(*args, "2b.xlsx", samples.to_bytes(book))

    def replace_2b(self, invoices):
        old = next(f for f in list_files(self.session, self.claim) if f.kind is FileKind.TWO_B)
        remove_file(self.session, self.store, self.client, self.claim.id, old.id)
        self.upload(invoices)
        fill_claim(self.session, self.client, self.claim.id)

    def add_register(self, items):
        register = samples.to_bytes(samples.register(items))
        args = (self.session, self.store, self.client, self.claim.id)
        add_file(*args, "more.xlsx", register)
        fill_claim(self.session, self.client, self.claim.id)

    def page(self, **options):
        return list_rows(self.session, INWARD, self.client, self.claim.id, **options)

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

    def add_row(self, to, **typed):
        """One more item for this invoice. It's right unless `typed` says otherwise."""
        invoice = self.row(to).invoice
        cells = NEW_ITEM | {"gstin": invoice.gstin, "number": invoice.number} | typed
        return actions.add_row(self.session, self.client, self.claim.id, cells, invoice.id)

    def add_old_row(self):
        """A blank row at the end, which only older drafts can have."""
        work = Work(self.session, self.client, self.claim.id)
        work.add(SheetRow(added=True))
        return work.finish()

    def leave_out(self, number, out=True):
        invoice = self.row(number).invoice
        return actions.leave_out(
            self.session, self.client, self.claim.id, invoice.id, invoice.version, out=out
        )

    def choose(self, number, choice, option=""):
        invoice = self.row(number).invoice
        return actions.choose(
            self.session, self.client, self.claim.id, invoice.id, invoice.version, choice, option
        )

    def undo(self):
        return undo(self.session, INWARD, self.client, self.claim.id, self.page().last_change)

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


NEW_ITEM = {"hsn": "4819", "rate": "12", "category": "Inputs", "value": "1000"}


def random_change(review, random):
    """Any change a client could make, right or wrong."""
    shown = random.choice(review.page().rows)
    number = shown.invoice.number
    kind = random.randrange(10)
    if kind == 0:
        if random.random() < 0.3:
            return review.add_old_row()
        if shown.invoice.left_out or not shown.invoice.number:
            return None
        try:
            return review.add_row(number, hsn=random.choice(["4819", "8703", "640620"]))
        except Refused:
            return None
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
