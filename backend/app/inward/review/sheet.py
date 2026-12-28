"""One invoice of the 1A sheet with its rows, as the review works on it.

The fields have the same names as in the tables, so they're copied as they are.
"""

from dataclasses import asdict, dataclass, field, fields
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


ROW_FIELDS = tuple(f.name for f in fields(SheetRow))
INVOICE_FIELDS = tuple(f.name for f in fields(SheetInvoice) if f.name not in ("rows", "document"))


def to_saved(invoice: SheetInvoice) -> dict:
    """As plain text and numbers, for Undo."""
    return {name: _plain(getattr(invoice, name)) for name in INVOICE_FIELDS} | {
        "rows": [{name: _plain(value) for name, value in asdict(r).items()} for r in invoice.rows]
    }


def from_saved(saved: dict) -> SheetInvoice:
    values = {name: _read(SheetInvoice, name, value) for name, value in saved.items()}
    values["rows"] = [
        SheetRow(**{name: _read(SheetRow, name, value) for name, value in row.items()})
        for row in saved["rows"]
    ]
    return SheetInvoice(**values)


def _plain(value: object) -> object:
    return str(value) if isinstance(value, Decimal | Date) else value


_TYPES = {(kind, f.name): f.type for kind in (SheetRow, SheetInvoice) for f in fields(kind)}


def _read(kind: type, name: str, value: object) -> object:
    if value is None:
        return None
    wanted = _TYPES[kind, name]
    if wanted == Decimal | None:
        return Decimal(value)
    return Date.fromisoformat(value) if wanted == Date | None else value
