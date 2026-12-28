"""Step 2, Fill from 2B: everything an invoice has only once, and 2B's own amounts."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal

from app.core.dates import Month, financial_year
from app.core.document_type import DocumentType
from app.core.source import Source
from app.core.text import clean_name
from app.inward.amounts import Amounts
from app.readers.gstr_2b import Document

SUPPLY_TYPES = {
    False: "Inward Supplies from Registered Persons",
    True: "Inward Supplies liable to Reverse Charge (Registered Persons)",
}
REGULAR = "regular"


@dataclass(frozen=True)
class TwoBInvoice:
    """One invoice or note of 2B, with what the rules need to know of it."""

    document: Document  # as read, or as saved: both have the same fields
    month: Month
    amounts: Amounts
    cess: Decimal | None
    type: DocumentType | None

    @classmethod
    def of(
        cls, document: Document, month: Month, picked: DocumentType | None = None
    ) -> "TwoBInvoice":
        """The type is picked by the client only if 2B doesn't say it."""
        kind = document.type or picked
        amounts, cess = Amounts.of(document), document.cess
        if kind is DocumentType.CREDIT_NOTE:  # credit notes are always positive in 1A
            amounts = Amounts(*map(abs, amounts.each))
            cess = cess and abs(cess)
        return cls(document, month, amounts, cess or None, kind)

    @property
    def is_note(self) -> bool:
        return self.type is not DocumentType.INVOICE

    @property
    def year(self) -> str:
        return financial_year(self.document.date) if self.document.date else ""

    @property
    def rate_date(self) -> date:
        """The date whose GST rates apply. Without one, the 2B month is the nearest known."""
        return self.document.date or self.month.last_day

    @property
    def identity(self) -> tuple[str, str, str, str]:
        """What makes it the same document, even in another file."""
        document = self.document
        return document.type or "", document.gstin, document.number.upper(), self.year


def is_covered(document: Document) -> bool:
    """Types other than Regular, such as SEZ, are to be decided later. They're only listed."""
    return document.invoice_type.lower() in ("", REGULAR)


@dataclass(frozen=True)
class Details:
    """The 1A columns that are the same on every row of an invoice."""

    supply_type: str
    gstin: str
    name: str
    document_type: str
    number: str
    port_code: str
    date: date | None
    return_period: str


DETAIL_SOURCES = {
    field: Source.TWO_B
    for field in (
        "supply_type", "gstin", "name", "document_type", "number", "date", "return_period",
    )
}  # fmt: skip


def fill_details(invoice: TwoBInvoice) -> Details:
    """Whatever is unclear in 2B stays blank, and is an error in the review."""
    document = invoice.document
    return Details(
        supply_type=SUPPLY_TYPES.get(document.reverse_charge, ""),
        gstin=document.gstin,
        name=clean_name(document.name),
        document_type=document.type or "",
        number=document.number,
        port_code="",
        date=document.date,
        return_period=invoice.month.as_period,
    )
