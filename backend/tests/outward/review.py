"""A claim with its outward side filled and open in the Review screen."""

from app.core.file_kind import FileKind
from app.core.finding import Refused
from app.outward.claim import fill_claim
from app.outward.review import actions
from app.outward.review.columns import COLUMNS, DETAILS
from app.outward.review.side import OUTWARD
from app.review.change import undo
from app.review.listing import list_rows
from app.setup.claims import start_claim
from app.setup.items import list_items
from app.setup.upload import add_file, list_files, remove_file, set_ticks
from tests.samples import sales as samples
from tests.samples import workbooks

NEW_ITEM = {"document_type": "Invoice/Bill of Entry", "hsn": "4819", "rate": "12", "value": "1000"}


class Review:
    def __init__(self, session, store, client, sales, lines=None, totals=(), month=samples.MARCH,
                 hsns=()):  # fmt: skip
        """Lines are the sales in the register, if it doesn't have the same as GSTR-1."""
        self.session, self.store, self.client, self.month = session, store, client, month
        self.claim = start_claim(session, client)
        name = {3: "March", 2: "February"}[month.month]
        bought = workbooks.march().invoices if month == samples.MARCH else ()
        two_b = workbooks.gstr_2b(bought, period=(name, "2024-25"))
        self.add("2b.xlsx", workbooks.to_bytes(two_b))
        self.add_gstr_1(sales, totals, hsns)
        lines = sales if lines is None else lines
        if lines:
            self.add("sales.xlsx", workbooks.to_bytes(samples.sales_register(lines)))
        set_ticks(session, client, self.claim.id, final_2b=True, register=True)
        self.fill()

    def add(self, name, content, **more):
        return add_file(self.session, self.store, self.client, self.claim.id, name, content, **more)

    def add_gstr_1(self, sales, totals=(), hsns=()):
        """The HSNs are the lines of its HSN summary."""
        summary = samples.hsn_summary(hsns)
        made = samples.gstr_1(sales, totals, month=self.month.as_claim, hsn=summary)
        self.add("R1.json", samples.to_json(made))

    def replace_gstr_1(self, sales, totals=()):
        for file in list_files(self.session, self.claim):
            if file.kind is FileKind.GSTR_1:
                remove_file(self.session, self.store, self.client, self.claim.id, file.id)
        self.add_gstr_1(sales, totals)
        self.fill()

    def fill(self):
        self.filled = fill_claim(self.session, self.client, self.claim.id)

    def page(self, **options):
        return list_rows(self.session, OUTWARD, self.client, self.claim.id, **options)

    def row(self, number, place=0):
        return [r for r in self.page().rows if r.invoice.number == number][place]

    def errors(self, number, place=0):
        return [mark["name"] for mark in self.row(number, place).errors]

    def notes(self, number, place=0):
        return [mark["name"] for mark in self.row(number, place).notes]

    def amounts(self, number):
        names = ("hsn", "rate", "value", "igst", "cgst", "sgst", "cess")
        return [
            tuple(getattr(r.row, name) for name in names)
            for r in self.page().rows
            if r.invoice.number == number
        ]

    def type(self, number, name, typed, place=0):
        shown = self.row(number, place)
        seen = (shown.invoice if name in DETAILS else shown.row).version
        args = self.session, self.client, self.claim.id, shown.row.id, seen, name, typed
        return actions.change_cell(*args)

    def add_row(self, number, **typed):
        cells = NEW_ITEM | {"number": number} | typed
        return actions.add_row(self.session, self.client, self.claim.id, cells)

    def remove_row(self, number, place=0):
        row = self.row(number, place).row
        return actions.remove_row(self.session, self.client, self.claim.id, row.id, row.version)

    def leave_out(self, number, out=True):
        invoice = self.row(number).invoice
        args = self.session, self.client, self.claim.id, invoice.id, invoice.version
        return actions.leave_out(*args, out=out)

    def leave_out_row(self, place=0, out=True):
        row = self.row("B2COTH", place).row
        args = self.session, self.client, self.claim.id, row.id, row.version
        return actions.leave_out_row(*args, out=out)

    def choose(self, number, choice, place=0):
        shown = self.row(number, place)
        args = self.session, self.client, self.claim.id, shown.invoice.id, shown.invoice.version
        return actions.choose(*args, choice, row_id=shown.row.id)

    def offers(self):
        return actions.list_offers(self.session, self.client, self.claim.id)

    def use_suggestions(self, picked=None):
        """Without any picked: each that has only one HSN."""
        picked = picked or {o.key: o.hsns[0] for o in self.offers() if len(o.hsns) == 1}
        return actions.use_suggestions(self.session, self.client, self.claim.id, picked)

    def undo(self):
        return undo(self.session, OUTWARD, self.client, self.claim.id, self.page().last_change)

    def items(self):
        return {entry.item: entry.hsn for entry in list_items(self.session, self.client)}

    def everything(self):
        """All that's shown, except versions."""
        return [
            (r.serial, r.status, r.more, r.errors, r.notes, r.choices, r.invoice.id, r.row.id,
             r.left_out, r.row.unreadable, r.invoice.unreadable, r.row.sources,
             r.invoice.sources, r.row.added,
             *(getattr(r.row if hasattr(r.row, name) else r.invoice, name) for name in COLUMNS))
            for r in self.page().rows
        ]  # fmt: skip


def random_change(review, random):
    """Any change a client could make, right or wrong."""
    shown = random.choice(review.page().rows)
    number, small = shown.invoice.number, shown.alone
    kind = random.randrange(8)
    args = review.session, review.client, review.claim.id
    if kind == 0:
        if shown.left_out or not number:
            return None
        try:
            return review.add_row(number, hsn=random.choice(["4819", "640299", "x"]))
        except Refused:
            return None
    if kind == 1:
        if small:
            row = shown.row
            return actions.leave_out_row(*args, row.id, row.version, out=not shown.left_out)
        invoice = shown.invoice
        return actions.leave_out(*args, invoice.id, invoice.version, out=not shown.left_out)
    if kind == 2 and any(len(offer.hsns) == 1 for offer in review.offers()):
        return review.use_suggestions()
    offered = [c for mark in (*shown.errors, *shown.notes) for c in mark.get("choices", ())]
    if kind == 3 and offered:
        invoice = shown.invoice
        return actions.choose(*args, invoice.id, invoice.version, offered[0], row_id=shown.row.id)
    if kind == 4 and shown.row.added and shown.invoice_rows > 1:
        return actions.remove_row(*args, shown.row.id, shown.row.version)
    name, typed = random.choice([
        ("number", "SF/101"), ("number", "SF/102"), ("number", ""), ("date", "x"),
        ("date", "05-03-2025"), ("supply_type", "B2C-Large"), ("document_type", "Debit Note"),
        ("document_type", "Credit Note"), ("hsn", "4819"), ("hsn", "640299"), ("hsn", ""),
        ("hsn", "x"), ("rate", "12"), ("rate", "18"), ("rate", "x"), ("rate", ""),
        ("value", "5000"), ("value", ""), ("cgst", "300"), ("sgst", "300"), ("igst", "5"),
        ("cess", "7"),
    ])  # fmt: skip
    if small and name in DETAILS:
        return None
    seen = (shown.invoice if name in DETAILS else shown.row).version
    return actions.change_cell(*args, shown.row.id, seen, name, typed)
