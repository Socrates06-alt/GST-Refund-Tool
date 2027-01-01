"""Suggests an HSN for a row that has none, from the other rows of the claim."""

from collections import Counter, defaultdict
from collections.abc import Hashable, Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from sqlalchemy import ColumnElement, Row, Select, select
from sqlalchemy.orm import Session

from app.core.document_type import DocumentType
from app.core.hsn import check_hsn
from app.core.money import write_rate
from app.readers.register_lines import item_key
from app.storage.tables import Claim, OutwardInvoice, OutwardRow


class HasItems(Protocol):
    items: Sequence[str]
    groups: Sequence[str]
    rate: Decimal | None


@dataclass(frozen=True)
class Suggestion:
    """One HSN to confirm, or several to pick from."""

    hsns: tuple[str, ...]
    why: str


@dataclass(frozen=True)
class Blank:
    """A row without an HSN, with what's needed to check it alone."""

    invoice_id: int
    gstin: str
    name: str
    document_type: str
    items: Sequence[str]
    groups: Sequence[str]
    options: Sequence[str]
    rate: Decimal | None
    saved: Sequence[dict]  # its errors, as last found


class Suggestions:
    def __init__(self, known: Iterable[Row], blanks: Sequence[Blank]) -> None:
        """Known are the rows with an HSN: gstin, document_type, rate, groups and hsn."""
        self.blanks = blanks
        self._by_group: dict[Hashable, set[str]] = defaultdict(set)
        self._by_buyer: dict[Hashable, set[str]] = defaultdict(set)
        for gstin, document_type, rate, groups, hsn in known:
            if check_hsn(hsn) or rate is None:
                continue
            for group in groups:
                self._by_group[item_key(group), rate].add(hsn)
            if gstin and document_type == DocumentType.INVOICE:
                self._by_buyer[gstin, rate].add(hsn)
        self._rows_with = Counter(item_key(blank.items[0]) for blank in blanks if blank.items)
        # An item at two rates can have two suggestions, but it has one HSN
        self._by_item: dict[str, set[str]] = defaultdict(set)
        for blank in blanks:
            if blank.items and (hsn := self._of_group(blank)):
                self._by_item[item_key(blank.items[0])].add(hsn)

    def rows_with(self, item: str) -> int:
        """How many rows of the claim ask for this item's HSN."""
        return self._rows_with[item_key(item)]

    def find(self, gstin: str, row: HasItems) -> Suggestion | None:
        if row.rate is None:
            return None
        at = f"at {write_rate(row.rate)}%"
        if row.items:
            hsns = sorted(self._by_item.get(item_key(row.items[0]), ()))
            if len(hsns) > 1:
                why = f"The items like {row.items[0]} have {len(hsns)} HSNs, one at each tax rate."
                return Suggestion(tuple(hsns), why)
            if not self._of_group(row):
                return None
            groups = " and ".join(row.groups)
            return Suggestion(tuple(hsns), f"Every other {groups} item {at} has it")
        hsns = tuple(sorted(self._by_buyer.get((gstin, row.rate), ())))
        if not hsns:
            return None
        if len(hsns) == 1:
            return Suggestion(hsns, f"It's the only HSN this buyer bought {at}")
        return Suggestion(hsns, f"This buyer bought items with {len(hsns)} HSNs {at}.")

    def _of_group(self, row: HasItems) -> str:
        """Blank if its stock group has none at this rate, or several."""
        found = [self._by_group.get((item_key(group), row.rate), set()) for group in row.groups]
        hsns = set().union(*found)
        return hsns.pop() if len(hsns) == 1 else ""


def load_suggestions(session: Session, claim: Claim) -> Suggestions:
    document, row = OutwardInvoice, OutwardRow
    query = _rows(
        claim,
        row.hsn == "",
        *(document.id, document.gstin, document.name, document.document_type),
        *(row.items, row.groups, row.hsn_options, row.rate, row.errors),
    )
    blanks = [Blank(*found) for found in session.execute(query)]
    if not blanks:
        return Suggestions((), ())
    known = _rows(
        claim,
        row.hsn != "",
        *(document.gstin, document.document_type, row.rate, row.groups, row.hsn),
    )
    return Suggestions(session.execute(known.distinct()).all(), blanks)


def _rows(claim: Claim, which: ColumnElement[bool], *columns: ColumnElement) -> Select:
    return (
        select(*columns)
        .join(OutwardInvoice, OutwardInvoice.id == OutwardRow.invoice_id)
        .select_from(OutwardRow)
        .where(
            OutwardInvoice.claim_id == claim.id,
            ~OutwardInvoice.left_out,
            ~OutwardRow.left_out,
            which,
        )
    )
