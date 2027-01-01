"""Step 5, Compare a matched invoice with GSTR-1, and give each of its lines a tax rate."""

from collections import defaultdict
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from app.core.amounts import Amounts
from app.core.money import add_up, agree, tax_at, to_paisa
from app.outward.from_gstr1 import Part, Sale
from app.readers.register import Entry, Item
from app.readers.register_lines import how_many_times, one_set, register_rate


class Totals(StrEnum):
    AGREE = "Agrees"
    REPEAT_REMOVED = "Repeat removed"
    DIFFERENT = "Doesn't add up"


@dataclass(frozen=True)
class Line:
    """A line of the register, with the rate it has in 1A. None if that's unclear."""

    item: Item
    rate: Decimal | None


@dataclass(frozen=True)
class Comparison:
    result: Totals
    lines: tuple[Line, ...]  # without those at 0%
    old_rates: tuple[Decimal, ...] = ()  # the register's, if GSTR-1's tax was used instead

    @property
    def settled(self) -> bool:
        """The lines can be made to equal GSTR-1."""
        return self.result is not Totals.DIFFERENT


def line_rate(item: Item, known: Sequence[Decimal]) -> Decimal:
    """The register's rate. Without one, it's from the tax, as the nearest rate GSTR-1 has."""
    _, rate = register_rate(item)
    if rate is not None:
        return rate
    value, tax = add_up(item.value), add_up(item.igst, item.cgst, item.sgst)
    if not tax or not value:
        return Decimal(0)
    nearest = min(known, key=lambda each: abs(tax_at(value, each) - tax), default=None)
    if nearest is not None and agree(tax_at(value, nearest), tax):
        return nearest
    return to_paisa(tax * 100 / value)


def taxed(items: Sequence[Item]) -> list[Item]:
    return [item for item in items if line_rate(item, ())]


def compare(sale: Sale, entry: Entry) -> Comparison:
    items, times = _lines_that_agree(sale, entry)
    if items is None:
        return Comparison(Totals.DIFFERENT, _with_own_rates(sale, entry.items))
    result = Totals.REPEAT_REMOVED if times > 1 else Totals.AGREE
    lines = _with_gstr1_rates(sale, items)
    if _tax_agrees(sale, items, lines):
        return Comparison(result, lines)
    rates = sorted({line_rate(item, sale.rates) for item in items})
    return Comparison(result, lines, tuple(rates))


def _lines_that_agree(sale: Sale, entry: Entry) -> tuple[Sequence[Item] | None, int]:
    """Those whose value is GSTR-1's, and how many times the register has them."""
    whole = sale.whole
    for items in (entry.items, taxed(entry.items)):
        if agree(whole.value, Amounts.of(*items).value):
            return items, 1
    for items in (entry.items, taxed(entry.items)):
        register = Amounts.of(*items)
        times = how_many_times(register.value, whole.value)
        once = one_set(items, times) if times > 1 else []
        if once and register.agrees_with(whole.times(Decimal(times))):
            return once, times
    return None, 0


def _with_gstr1_rates(sale: Sale, items: Sequence[Item]) -> tuple[Line, ...]:
    """Only with several rates can it be unclear which one a line has."""
    if len(sale.parts) == 1 and sale.without_tax is None:
        return tuple(Line(item, sale.parts[0].rate) for item in items)
    by_rate: dict[Decimal, list[Item]] = defaultdict(list)
    for item in items:
        by_rate[line_rate(item, sale.rates)].append(item)
    expected = {part.rate: part.amounts.value for part in sale.parts}
    if sale.without_tax is not None:
        expected[Decimal(0)] = sale.without_tax
    fits = {
        rate
        for rate, same in by_rate.items()
        if rate in expected and agree(expected[rate], Amounts.of(*same).value)
    }
    lines = [
        Line(item, rate if (rate := line_rate(item, sale.rates)) in fits else None)
        for item in items
    ]
    return tuple(line for line in lines if line.rate != 0)


def _with_own_rates(sale: Sale, items: Sequence[Item]) -> tuple[Line, ...]:
    """They don't add up, so nothing is made to fit. A rate GSTR-1 doesn't have is unclear."""
    if len(sale.parts) == 1 and sale.without_tax is None:
        return tuple(Line(item, sale.parts[0].rate) for item in items)
    lines = [(item, line_rate(item, sale.rates)) for item in items]
    return tuple(
        Line(item, rate if rate in sale.rates else None) for item, rate in lines if rate != 0
    )


def _tax_agrees(sale: Sale, items: Sequence[Item], lines: Sequence[Line]) -> bool:
    """While a rate is unclear, there's nothing to say about the tax."""
    if any(line.rate is None for line in lines):
        return True
    same_rates = all(line.rate == line_rate(line.item, sale.rates) for line in lines)
    return same_rates and sale.whole.agrees_with(Amounts.of(*items))


# --- The tax on a part of a bill ----------------------------------------------------------


def taxes_at(value: Decimal, rate: Decimal, like: Amounts) -> Amounts:
    """Value × rate, under the same heads and in the same proportion as this bill has them."""
    if not like.tax:
        return Amounts(value)
    tax = tax_at(value, rate)
    return Amounts(value, *(tax * head / like.tax for head in like.each[1:]))


def part_at(parts: Sequence[Part], rate: Decimal | None) -> Part | None:
    return next((part for part in parts if part.rate == rate), None)
