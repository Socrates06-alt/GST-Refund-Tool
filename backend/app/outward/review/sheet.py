"""One document of the outward sheet with its rows, as the review works on it.

The fields have the same names as in the tables, so they're copied as they are.
"""

from dataclasses import dataclass, field
from datetime import date as Date
from decimal import Decimal

from app.core.amounts import Amounts, total
from app.core.document_type import DocumentType
from app.core.money import add_up
from app.core.source import Source
from app.outward.from_gstr1 import SMALL_DETAILS, Details, Part, Sale, SupplyType, fill_details


@dataclass
class SheetRow:
    id: int | None = None  # None until it's saved
    added: bool = False
    left_out: bool = False  # only in B2C-Small
    items: list = field(default_factory=list)
    groups: list = field(default_factory=list)
    hsn_options: list = field(default_factory=list)

    hsn: str = ""
    value: Decimal | None = None
    rate: Decimal | None = None
    igst: Decimal | None = None
    cgst: Decimal | None = None
    sgst: Decimal | None = None
    cess: Decimal | None = None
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
    document_type: str = ""
    number: str = ""
    date: Date | None = None
    sources: dict = field(default_factory=dict)
    unreadable: dict = field(default_factory=dict)

    gstin: str = ""
    name: str = ""
    match: str | None = None
    register_number: str = ""
    register_gstin: str = ""
    register_value: Decimal | None = None
    register_tax: Decimal | None = None
    totals: str | None = None
    old_rates: list = field(default_factory=list)

    left_out: bool = False
    match_removed: bool = False

    rows: list[SheetRow] = field(default_factory=list)
    # GSTR-1's own values, whatever the client has changed. For B2C-Small, its total at each rate
    document: Sale | tuple[Part, ...] | None = field(default=None, compare=False)

    @property
    def is_small(self) -> bool:
        return self.supply_type == SupplyType.B2C_SMALL

    @property
    def is_note(self) -> bool:
        return self.document_type in (DocumentType.CREDIT_NOTE, DocumentType.DEBIT_NOTE)

    @property
    def parts(self) -> tuple[Part, ...]:
        """What GSTR-1 has at each rate."""
        return self.document.parts if isinstance(self.document, Sale) else self.document or ()

    @property
    def rates(self) -> list[Decimal]:
        return [part.rate for part in self.parts if part.rate is not None]

    @property
    def gstr1(self) -> Amounts:
        """What GSTR-1 has in all."""
        return total(part.amounts for part in self.parts)

    @property
    def gstr1_cess(self) -> Decimal:
        return add_up(*(part.cess for part in self.parts))

    @property
    def original(self) -> Details:
        return fill_details(self.document.document) if not self.is_small else SMALL_DETAILS

    @property
    def used_rows(self) -> list[SheetRow]:
        """Those that go into 1A."""
        return [] if self.left_out else [row for row in self.rows if not row.left_out]
