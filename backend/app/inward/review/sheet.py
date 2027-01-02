"""One invoice of the 1A sheet with its rows, as the review works on it.

The fields have the same names as in the tables, so they're copied as they are.
"""

from dataclasses import dataclass, field
from datetime import date as Date
from decimal import Decimal

from app.core.dates import Month
from app.core.document_type import DocumentType
from app.core.source import Source
from app.inward.from_2b import TwoBInvoice
from app.readers.gstr_2b import Document

ADDED = "Added"  # starts the identity of an invoice the client added, which isn't in 2B


@dataclass
class SheetRow:
    id: int | None = None  # None until it's saved
    added: bool = False
    items: list = field(default_factory=list)
    fixed_asset: bool = False

    hsn: str = ""
    rate: Decimal | None = None
    category: str = ""
    value: Decimal | None = None
    igst: Decimal | None = None
    cgst: Decimal | None = None
    sgst: Decimal | None = None
    cess: Decimal | None = None
    total_tax: Decimal | None = None
    blocked: str = ""
    eligible: str = ""
    eligible_itc: Decimal | None = None
    sources: dict = field(default_factory=dict)
    unreadable: dict = field(default_factory=dict)

    def is_typed(self, name: str) -> bool:
        return self.sources.get(name) == Source.TYPED


@dataclass
class SheetInvoice:
    id: int | None = None
    identity: list = field(default_factory=list)
    document_id: int | None = None
    position: int = 0

    supply_type: str = ""
    gstin: str = ""
    name: str = ""
    document_type: str = ""
    number: str = ""
    port_code: str = ""
    date: Date | None = None
    return_period: str = ""
    sources: dict = field(default_factory=dict)
    unreadable: dict = field(default_factory=dict)

    match: str | None = None
    register_number: str = ""
    register_value: Decimal | None = None
    register_tax: Decimal | None = None
    totals: str | None = None
    old_rates: list = field(default_factory=list)

    left_out: bool = False
    match_removed: bool = False
    use_2b: bool = False
    bill_confirmed: list = field(default_factory=list)

    rows: list[SheetRow] = field(default_factory=list)
    document: tuple[Document, Month] | None = field(default=None, compare=False)

    @property
    def is_added(self) -> bool:
        return self.identity[:1] == [ADDED]

    @property
    def two_b(self) -> TwoBInvoice | None:
        """2B's own values, whatever the client has changed. None if it isn't in 2B."""
        if self.document is None:
            return None
        picked = DocumentType(self.document_type) if self.document_type else None
        return TwoBInvoice.of(*self.document, picked)

    @property
    def rate_date(self) -> Date:
        """The date whose rates and 17(5) list apply."""
        return self.date or self.two_b.rate_date
