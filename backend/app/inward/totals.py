"""Step 4, Compare the totals of a matched invoice with 2B."""

from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from app.core.amounts import Amounts
from app.core.money import agree
from app.inward.from_2b import TwoBInvoice
from app.lists.gst_rates import rate_from_tax
from app.readers.register import Entry, Item
from app.readers.register_lines import how_many_times, one_set, usable_hsn


class Totals(StrEnum):
    AGREE = "Agrees"
    RATE_FROM_2B = "2B's rate used"
    # The register is 2 or more times 2B
    REPEAT_REMOVED = "Repeat removed"  # every line is repeated exactly
    OTHER_HSN = "Entered with another HSN"  # each line is the whole bill, but the HSNs differ
    MANY_TIMES = "Entered more than once"  # any other
    DIFFERENT = "Doesn't add up"


@dataclass(frozen=True)
class Comparison:
    result: Totals
    items: Sequence[Item]  # the register's lines to use
    rate: Decimal | None = None  # 2B's rate, if it's to be used
    share: int = 1  # each item is divided by this

    @property
    def settled(self) -> bool:
        """The items can be made to equal 2B."""
        if self.result is Totals.MANY_TIMES:
            return self.share > 1
        return self.result not in (Totals.OTHER_HSN, Totals.DIFFERENT)


def compare(
    invoice: TwoBInvoice, entry: Entry, register: Amounts, *, use_2b: bool = False
) -> Comparison:
    """The client's choice to use 2B's amounts matters only if the register is some times 2B."""
    two_b, items = invoice.amounts, entry.items
    if two_b.agrees_with(register):
        return Comparison(Totals.AGREE, items)
    if agree(two_b.value, register.value):
        # The right tax, but booked as IGST instead of CGST and SGST, or the other way round
        if agree(two_b.tax, register.tax) and all(i.cgst_rate == i.sgst_rate for i in items):
            return Comparison(Totals.AGREE, items)
        rate = rate_from_tax(two_b.value, two_b.tax, invoice.rate_date, is_note=invoice.is_note)
        if rate is not None:
            return Comparison(Totals.RATE_FROM_2B, items, rate)
    times = how_many_times(register.value, two_b.value)
    if times < 2 or not register.agrees_with(two_b.times(Decimal(times))):
        return Comparison(Totals.DIFFERENT, items)
    if once := one_set(items, times):
        return Comparison(Totals.REPEAT_REMOVED, once)
    if len({usable_hsn(i) for i in items}) > 1 and all(
        two_b.agrees_with(Amounts.of(i)) for i in items
    ):
        return Comparison(Totals.OTHER_HSN, items)
    return Comparison(Totals.MANY_TIMES, items, share=times if use_2b else 1)
