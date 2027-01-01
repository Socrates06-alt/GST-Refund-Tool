"""A bill's value and taxes, whether from the portal's file or from a register."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from app.core.money import ZERO, add_up, agree, to_paisa


class HasAmounts(Protocol):
    value: Decimal | None
    igst: Decimal | None
    cgst: Decimal | None
    sgst: Decimal | None


@dataclass(frozen=True)
class Amounts:
    """Without cess, as the register doesn't have it."""

    value: Decimal = ZERO
    igst: Decimal = ZERO
    cgst: Decimal = ZERO
    sgst: Decimal = ZERO

    @classmethod
    def of(cls, *sources: HasAmounts) -> "Amounts":
        """Added up. Blanks count as 0."""
        return cls(
            value=add_up(*(source.value for source in sources)),
            igst=add_up(*(source.igst for source in sources)),
            cgst=add_up(*(source.cgst for source in sources)),
            sgst=add_up(*(source.sgst for source in sources)),
        )

    @property
    def tax(self) -> Decimal:
        return self.igst + self.cgst + self.sgst

    @property
    def each(self) -> tuple[Decimal, ...]:
        return self.value, self.igst, self.cgst, self.sgst

    def times(self, number: Decimal) -> "Amounts":
        return Amounts(*(amount * number for amount in self.each))

    def minus(self, other: "Amounts") -> "Amounts":
        return self.plus(other.times(Decimal(-1)))

    def plus(self, other: "Amounts") -> "Amounts":
        return Amounts(*(a + b for a, b in zip(self.each, other.each, strict=True)))

    def agrees_with(self, other: "Amounts") -> bool:
        """The value and each tax are equal, within ₹1."""
        return all(agree(a, b) for a, b in zip(self.each, other.each, strict=True))


def total(amounts: Iterable[Amounts]) -> Amounts:
    result = Amounts()
    for one in amounts:
        result = result.plus(one)
    return result


def under_heads_of(one: Amounts, whole: Amounts) -> Amounts:
    """The same tax, as IGST or as CGST and SGST, whichever the whole bill has."""
    if whole.igst and not (whole.cgst or whole.sgst):
        return Amounts(one.value, igst=one.tax)
    if not whole.igst and one.igst:
        return Amounts(one.value, cgst=one.tax / 2, sgst=one.tax / 2)
    return one


def made_equal(amounts: Sequence[Amounts], whole: Amounts) -> list[Amounts]:
    """Rounds each part. What's left over goes to the largest, or the first of the largest."""
    rounded = [Amounts(*map(to_paisa, one.each)) for one in amounts]
    largest = max(range(len(rounded)), key=lambda place: rounded[place].value)
    left_over = whole.minus(total(rounded))
    rounded[largest] = rounded[largest].plus(left_over)
    return rounded
