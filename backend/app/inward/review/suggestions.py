"""Suggests a category for a supplier and HSN that the master doesn't have yet."""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from app.core.category import Category
from app.core.file_kind import FileKind
from app.core.hsn import check_hsn, is_service
from app.inward.review.sheet import ADDED
from app.inward.rows import Master
from app.readers.master import MasterRow
from app.readers.register_lines import item_key, stock_group
from app.setup.master import usable_master
from app.setup.wording import gstin_finding
from app.storage.tables import Claim, ClaimFile, Client, InwardInvoice, InwardRow, RegisterItem


@dataclass(frozen=True)
class Blank:
    """A row without a category."""

    gstin: str
    name: str
    hsn: str
    number: str
    items: Sequence[str]
    fixed_asset: bool


@dataclass
class Offer:
    """One question to the client: a supplier and HSN, and every invoice its category fills."""

    key: str
    gstin: str
    supplier: str
    hsn: str
    category: str
    why: str
    numbers: list[str]  # of the invoices, one for each row


class Suggestions:
    def __init__(self, known: Iterable[MasterRow], lines: Iterable[RegisterItem]) -> None:
        """Known are the master's usable rows, and lines are those of the claim's registers."""
        known = list(known)
        master = Master(known)
        self._of_hsn: dict[str, set[str]] = defaultdict(set)
        for row in known:
            self._of_hsn[row.hsn].add(row.category)
        self._names: dict[str, str] = {}  # a stock group as the register first has it
        self._groups: dict[str, set[str]] = defaultdict(set)  # of each item
        self._of_group: dict[str, set[str]] = defaultdict(set)
        for line in lines:
            if not (name := stock_group(line)):
                continue
            group = item_key(name)
            self._names.setdefault(group, name)
            self._groups[item_key(line.item)].add(group)
            if not is_service(line.hsn) and (category := master.category(line.gstin, line.hsn)):
                self._of_group[group].add(category)

    def find(self, hsn: str, rows: Sequence[Blank]) -> tuple[str, str] | None:
        """The category and why, for all the rows of one supplier and HSN. It asks in this order."""
        if all(row.fixed_asset for row in rows):
            return Category.CAPITAL_GOODS, "The register has it under Fixed Asset"
        if any(row.fixed_asset for row in rows):
            return None  # one category can't be right for all of them
        if categories := self._of_hsn.get(hsn):
            return _only(categories, "Every other supplier with this HSN in the master has it")
        groups = {
            group
            for row in rows
            for item in row.items
            for group in self._groups.get(item_key(item), ())
        }
        categories = {category for group in groups for category in self._of_group.get(group, ())}
        names = " and ".join(sorted(self._names[group] for group in groups))
        return _only(categories, f"Every other {names} item in the master has it")


def _only(categories: set[str], why: str) -> tuple[str, str] | None:
    return (next(iter(categories)), why) if len(categories) == 1 else None


def load_offers(session: Session, claim: Claim) -> list[Offer]:
    """Every supplier and HSN with a category to confirm, in the order of the sheet."""
    client = session.get(Client, claim.client_id)
    blanks: dict[tuple[str, str], list[Blank]] = defaultdict(list)
    for found in session.execute(_blank_rows(claim)):
        blank = Blank(*found)
        if not check_hsn(blank.hsn) and not is_service(blank.hsn):
            blanks[blank.gstin, blank.hsn].append(blank)
    if not blanks:
        return []
    known = usable_master(session, client)
    master = Master(known)
    suggestions = Suggestions(known, session.execute(_register_lines(claim)))
    offers = []
    for (gstin, hsn), rows in blanks.items():
        # One the master has, though the row is blank, is a question for the review
        if master.category(gstin, hsn) or gstin_finding(gstin, client.gstin):
            continue
        if found := suggestions.find(hsn, rows):
            category, why = found
            numbers = [row.number for row in rows]
            offer = Offer(f"{gstin} {hsn}", gstin, rows[0].name, hsn, category, why, numbers)
            offers.append(offer)
    return offers


def count_suggested(session: Session, claim: Claim) -> int:
    """How many rows have a category to confirm."""
    return sum(len(offer.numbers) for offer in load_offers(session, claim))


def _blank_rows(claim: Claim) -> Select:
    invoice, row = InwardInvoice, InwardRow
    return (
        select(invoice.gstin, invoice.name, row.hsn, invoice.number, row.items, row.fixed_asset)
        .join(invoice, invoice.id == row.invoice_id)
        .where(
            invoice.claim_id == claim.id,
            invoice.identity[0].astext != ADDED,
            ~invoice.left_out,
            row.category == "",
            row.hsn != "",
        )
        .order_by(invoice.position, row.position)
    )


def _register_lines(claim: Claim) -> Select:
    line = RegisterItem
    return (
        select(line.gstin, line.hsn, line.item, line.group)
        .join(ClaimFile, ClaimFile.id == line.file_id)
        .where(ClaimFile.claim_id == claim.id, ClaimFile.kind == FileKind.REGISTER)
        .where(line.group != "")
        .distinct()
        .order_by(line.group, line.item, line.gstin, line.hsn)
    )
