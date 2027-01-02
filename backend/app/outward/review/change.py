"""One change by the client in the outward sheet, and the HSNs it saves."""

from collections.abc import Collection

from sqlalchemy import select

from app.core.hsn import check_hsn
from app.core.source import Source
from app.outward.review.edit import fill_hsn, join_alike
from app.outward.review.sheet import SheetRow
from app.outward.review.side import OUTWARD
from app.readers.register_lines import item_key
from app.review.change import Work as SharedWork
from app.setup.items import list_items, save_item, usable_items
from app.storage.tables import OutwardInvoice, OutwardRow


class Work(SharedWork):
    """An outward change, with what it saves in Items."""

    side = OUTWARD

    def save_answer(self, row: SheetRow) -> None:
        """Saves the HSN of an item that was asked, and fills its other blank rows."""
        if row.items and not check_hsn(row.hsn):
            self.save_answers({item_key(row.items[0]): (row.items[0], row.hsn)})

    def save_answers(self, answers: dict[str, tuple[str, str]]) -> None:
        """By the item's key: its name and its HSN."""
        saved = {e.key for e in list_items(self.session, self.client) if not check_hsn(e.hsn)}
        for key, (item, hsn) in answers.items():
            if key not in saved:
                self.keep(save_item(self.session, self.client, item, hsn, found_in=self.claim))
        self._also_filled += self.fill_items({key: hsn for key, (_, hsn) in answers.items()})

    def fill_from_lists(self) -> int:
        """Fills the HSNs that Items has by now. Gives how many rows."""
        return self.fill_items(usable_items(self.session, self.client))

    def fill_items(self, hsns: dict[str, str]) -> int:
        count = 0
        for invoice in self.take(self._blank(hsns)):
            before = count
            for row in invoice.rows:
                if not row.hsn and row.items and (hsn := hsns.get(item_key(row.items[0]))):
                    fill_hsn(row, hsn, Source.SAVED_ANSWER)
                    count += 1
            if count > before:
                join_alike(invoice)
        return count

    def _blank(self, items: Collection[str]) -> set[int]:
        """Documents with a row of one of these items that has no HSN."""
        query = (
            select(OutwardRow.invoice_id, OutwardRow.items)
            .join(OutwardInvoice, OutwardInvoice.id == OutwardRow.invoice_id)
            .where(OutwardInvoice.claim_id == self.claim.id, OutwardRow.hsn == "")
        )
        return {
            invoice_id
            for invoice_id, names in self.session.execute(query)
            if names and item_key(names[0]) in items
        }
