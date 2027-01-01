"""Step 3, Fill from GSTR-1: everything a document has except its HSN."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.core.amounts import Amounts, total
from app.core.dates import financial_year
from app.core.document_type import DocumentType
from app.core.money import add_up
from app.core.source import Source
from app.readers.gstr1 import B2B, B2CL, CDNR, CDNUR, Document, RateLine


class SupplyType(StrEnum):
    B2B = "B2B"
    B2C_LARGE = "B2C-Large"
    B2C_SMALL = "B2C-Small"


SUPPLY_TYPES = {
    B2B: SupplyType.B2B,
    CDNR: SupplyType.B2B,
    B2CL: SupplyType.B2C_LARGE,
    CDNUR: SupplyType.B2C_LARGE,
}


@dataclass(frozen=True)
class Part:
    """What GSTR-1 has at one tax rate."""

    rate: Decimal | None
    amounts: Amounts
    cess: Decimal | None = None
    has_value: bool = True


def parts_of(lines: Iterable[RateLine]) -> tuple[Part, ...]:
    """One for each rate, in the order they come."""
    by_rate: dict[Decimal | None, list[RateLine]] = {}
    for line in lines:
        by_rate.setdefault(line.rate, []).append(line)
    return tuple(
        Part(
            rate,
            Amounts.of(*same),
            add_up(*(line.cess for line in same)) or None,
            has_value=any(line.value is not None for line in same),
        )
        for rate, same in by_rate.items()
    )


@dataclass(frozen=True)
class Sale:
    """A document of GSTR-1, with what the rules need to know of it."""

    document: Document  # as read, or as saved: both have the same fields
    parts: tuple[Part, ...]  # without what's at 0%, which 1A has no place for
    without_tax: Decimal | None = None  # the value at 0%

    @classmethod
    def of(cls, document: Document, lines: Iterable[RateLine]) -> "Sale":
        parts = parts_of(lines)
        free = [part.amounts.value for part in parts if part.rate == 0]
        return cls(
            document, tuple(part for part in parts if part.rate != 0), free[0] if free else None
        )

    @property
    def amounts(self) -> Amounts:
        """What must be in 1A."""
        return total(part.amounts for part in self.parts)

    @property
    def whole(self) -> Amounts:
        """With what's at 0%, as the register has it too."""
        return self.amounts.plus(Amounts(self.without_tax or Decimal(0)))

    @property
    def rates(self) -> list[Decimal]:
        return [part.rate for part in self.parts if part.rate is not None]

    @property
    def is_note(self) -> bool:
        return self.document.section in (CDNR, CDNUR)

    @property
    def year(self) -> str:
        return financial_year(self.document.date) if self.document.date else ""

    @property
    def identity(self) -> tuple[str, str, str]:
        """What makes it the same document, even in another file."""
        return self.document.type or "", self.document.number.upper(), self.year


@dataclass(frozen=True)
class Details:
    """The 1A columns that are the same on every row of a document."""

    supply_type: str
    document_type: str
    number: str
    date: date | None


DETAIL_SOURCES = dict.fromkeys(("supply_type", "document_type", "number", "date"), Source.GSTR_1)


def fill_details(document: Document) -> Details:
    """Whatever is unclear in GSTR-1 stays blank, and is an error in the review."""
    return Details(
        supply_type=SUPPLY_TYPES[document.section],
        document_type=document.type or "",
        number=document.number,
        date=document.date,
    )


# The utility wants these on every B2C-Small row
SMALL_DETAILS = Details(
    SupplyType.B2C_SMALL, DocumentType.INVOICE, number="B2COTH", date=date(2017, 7, 1)
)
SMALL_IDENTITY = (SupplyType.B2C_SMALL.value,)
