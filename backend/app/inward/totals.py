"""Step 4, Compare the totals of a matched invoice with 2B."""

from collections import Counter
from collections.abc import Hashable, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from app.core.hsn import check_hsn
from app.core.money import ZERO, agree
from app.inward.amounts import Amounts
from app.inward.from_2b import TwoBInvoice
from app.lists.gst_rates import rate_from_tax
from app.readers.register import Entry, Item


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
    if one_set := _one_set(items, times):
        return Comparison(Totals.REPEAT_REMOVED, one_set)
    if len({_hsn(i) for i in items}) > 1 and all(two_b.agrees_with(Amounts.of(i)) for i in items):
        return Comparison(Totals.OTHER_HSN, items)
    return Comparison(Totals.MANY_TIMES, items, share=times if use_2b else 1)


def how_many_times(value: Decimal, two_b: Decimal) -> int:
    """The nearest whole number."""
    return int((value / two_b).to_integral_value(ROUND_HALF_UP)) if two_b else 0


def _one_set(items: Sequence[Item], times: int) -> list[Item]:
    """The lines once, if each is there that many times. Otherwise none."""
    counts = Counter(map(_line, items))
    if any(count % times for count in counts.values()):
        return []
    needed = {line: count // times for line, count in counts.items()}
    kept = []
    for item in items:
        if needed[_line(item)]:
            needed[_line(item)] -= 1
            kept.append(item)
    return kept


def _line(item: Item) -> Hashable:
    """The same for a line entered again. Its name may be typed in another way the second time."""
    rates = item.igst_rate, item.cgst_rate, item.sgst_rate
    return _hsn(item), *(rate or ZERO for rate in rates), *Amounts.of(item).each


def _hsn(item: Item) -> str:
    """Something like BOX is no HSN."""
    return "" if check_hsn(item.hsn) else item.hsn
