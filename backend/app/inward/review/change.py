"""One change by the client in the inward sheet, and the answers it saves."""

from collections.abc import Collection
from uuid import uuid4

from sqlalchemy import ColumnElement, func, select, tuple_

from app.inward.review.check_details import check_details
from app.inward.review.check_row import check_row
from app.inward.review.edit import Lookups, fill_blanks
from app.inward.review.recheck import make_context
from app.inward.review.sheet import ADDED, SheetInvoice, SheetRow
from app.inward.review.side import INWARD
from app.inward.rows import Master
from app.lists.blocked_credit import BlockedAnswer, items_to_ask
from app.readers.master import MasterRow
from app.review.change import Work as SharedWork
from app.setup.blocked_credit import list_answers, save_answer
from app.setup.master import add_to_master, usable_master
from app.storage.tables import InwardInvoice, InwardRow


class Work(SharedWork):
    """An inward change, with what it saves in the master and the 17(5) list."""

    side = INWARD

    def add(self, row: SheetRow) -> SheetInvoice:
        """A new invoice at the end, for a row the client adds."""
        last = select(func.max(InwardInvoice.position)).where(
            InwardInvoice.claim_id == self.claim.id
        )
        invoice = SheetInvoice(
            identity=[ADDED, uuid4().hex],
            position=(self.session.scalar(last) or 0) + 1,
            rows=[row],
        )
        self._sheet.append(invoice)
        return invoice

    def lookups(self, invoice: SheetInvoice) -> Lookups:
        answers = {a.hsn: a.answer for a in list_answers(self.session, self.client)}
        return Lookups(Master(usable_master(self.session, self.client, [invoice.gstin])), answers)

    def all_lookups(self) -> Lookups:
        """For every supplier, when many invoices need them."""
        answers = {a.hsn: a.answer for a in list_answers(self.session, self.client)}
        return Lookups(Master(usable_master(self.session, self.client)), answers)

    # --- Saving the client's answers ------------------------------------------------------

    def save_answers(self, invoice: SheetInvoice, row: SheetRow) -> None:
        """Saves a new category or 17(5) answer, if the checks find nothing wrong in it.

        Other rows of the same supplier and HSN, or the same HSN, are filled if they're blank.
        """
        if invoice.two_b is None or invoice.left_out:
            return
        context = make_context(self.session, self.client, self.claim, [invoice.gstin])
        marks = [*check_details(invoice, context), *check_row(invoice, row, context)]
        wrong = {mark.field for mark in marks}
        if not wrong & {"gstin", "name", "hsn", "category"}:
            self._save_category(invoice, row, context.master)
        if not wrong & {"hsn", "blocked"}:
            self._save_blocked(invoice, row)

    def _save_category(self, invoice: SheetInvoice, row: SheetRow, master: Master) -> None:
        if master.category(invoice.gstin, row.hsn):
            return  # already there. The row can differ from it
        new = MasterRow(invoice.gstin, invoice.name, row.hsn, row.category)
        self.keep(add_to_master(self.session, self.client, new))
        self._fill_others(InwardInvoice.gstin == invoice.gstin, InwardRow.hsn == row.hsn)

    def save_categories(self, rows: Collection[MasterRow]) -> None:
        """Saves categories the client confirmed, and fills every blank row they're for."""
        for row in rows:
            self.keep(add_to_master(self.session, self.client, row))
        lookups = self.all_lookups()
        query = (
            select(InwardInvoice.id)
            .join(InwardRow, InwardRow.invoice_id == InwardInvoice.id)
            .where(InwardInvoice.claim_id == self.claim.id, InwardRow.category == "")
            .where(tuple_(InwardInvoice.gstin, InwardRow.hsn).in_([(r.gstin, r.hsn) for r in rows]))
        )
        for invoice in self.take(set(self.session.scalars(query))):
            self._also_filled += fill_blanks(invoice, lookups)

    def _save_blocked(self, invoice: SheetInvoice, row: SheetRow) -> None:
        saved = {answer.hsn for answer in list_answers(self.session, self.client)}
        asked = items_to_ask(row.hsn, invoice.rate_date)
        if row.hsn in saved or not asked or not row.is_typed("blocked"):
            return
        answer = BlockedAnswer(row.blocked)
        self.keep(save_answer(self.session, self.client, row.hsn, answer, found_in=self.claim))
        self._fill_others(InwardRow.hsn == row.hsn)

    def fill_from_lists(self) -> int:
        """Fills blank categories and 17(5) answers that the client's lists have by now.

        Gives how many rows. A blank HSN stays, as the item may be another one of that supplier.
        """
        lookups = self.all_lookups()
        master, answers = lookups.master, lookups.answers
        query = (
            select(InwardInvoice.id, InwardInvoice.gstin, InwardRow)
            .join(InwardRow, InwardRow.invoice_id == InwardInvoice.id)
            .where(InwardInvoice.claim_id == self.claim.id, InwardRow.hsn != "")
            .where((InwardRow.category == "") | (InwardRow.blocked == ""))
        )
        known = {
            invoice_id
            for invoice_id, gstin, row in self.session.execute(query)
            if (not row.category and master.category(gstin, row.hsn))
            or (not row.blocked and row.hsn in answers)
        }
        return sum(fill_blanks(invoice, lookups) for invoice in self.take(known))

    def _fill_others(self, *same: ColumnElement[bool]) -> None:
        query = (
            select(InwardInvoice.id)
            .join(InwardRow, InwardRow.invoice_id == InwardInvoice.id)
            .where(InwardInvoice.claim_id == self.claim.id, *same)
            .where((InwardRow.category == "") | (InwardRow.blocked == ""))
        )
        for invoice in self.take(set(self.session.scalars(query))):
            self._also_filled += fill_blanks(invoice, self.lookups(invoice))
