"""Step 4, Compare the totals of a matched invoice with 2B."""

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from app.core.money import agree
from app.inward.amounts import Amounts
from app.inward.from_2b import TwoBInvoice
from app.lists.gst_rates import rate_from_tax
from app.readers.register import Entry

TWICE = Decimal(2)


class Totals(StrEnum):
    AGREE = "Agrees"
    RATE_FROM_2B = "2B's rate used"
    DOUBLE = "Entered twice"
    DIFFERENT = "Doesn't add up"


@dataclass(frozen=True)
class Comparison:
    result: Totals
    rate: Decimal | None = None  # 2B's rate, if it's to be used
    confirmed: bool = False  # the client answered that it was entered twice

    @property
    def settled(self) -> bool:
        """The register's items can be used, and made to equal 2B."""
        if self.result is Totals.DOUBLE:
            return self.confirmed
        return self.result is not Totals.DIFFERENT


def compare(
    invoice: TwoBInvoice, entry: Entry, register: Amounts, *, entered_twice: bool | None = None
) -> Comparison:
    """The client's answer to "Entered twice in the register?" is needed only if it's double."""
    two_b = invoice.amounts
    if two_b.agrees_with(register):
        return Comparison(Totals.AGREE)
    if agree(two_b.value, register.value):
        # The right tax, but booked as IGST instead of CGST and SGST, or the other way round
        if agree(two_b.tax, register.tax) and all(i.cgst_rate == i.sgst_rate for i in entry.items):
            return Comparison(Totals.AGREE)
        rate = rate_from_tax(two_b.value, two_b.tax, invoice.rate_date, is_note=invoice.is_note)
        if rate is not None:
            return Comparison(Totals.RATE_FROM_2B, rate)
    if two_b.value and register.agrees_with(two_b.times(TWICE)):
        return Comparison(Totals.DOUBLE, confirmed=entered_twice is True)
    return Comparison(Totals.DIFFERENT)
