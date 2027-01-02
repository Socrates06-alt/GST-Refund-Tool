"""What both sides work out from the lines of a register."""

from collections import Counter, defaultdict
from collections.abc import Callable, Hashable, Iterable, Mapping, Sequence
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from app.core.amounts import Amounts
from app.core.hsn import check_hsn
from app.core.money import ZERO
from app.core.text import clean_text
from app.readers.register import Entry, Item

NOT_A_GROUP = "primary"  # what Tally shows for an item without a stock group


def usable_hsn(item: Item) -> str:
    """Something like BOX is no HSN."""
    return "" if check_hsn(item.hsn) else item.hsn


def item_key(name: str) -> str:
    """The same for the same item, whatever its capitals and spaces."""
    return clean_text(name).casefold()


def stock_group(item: Item) -> str:
    """Blank if it has none, so it's never used for a suggestion."""
    return "" if item_key(item.group) == NOT_A_GROUP else item.group


def register_rate(item: Item) -> tuple[bool, Decimal | None]:
    """Whether the register gives a rate, and the rate. If CGST and SGST differ, it's blank."""
    if item.igst_rate:
        return True, item.igst_rate
    if item.cgst_rate or item.sgst_rate:
        same = item.cgst_rate == item.sgst_rate
        return True, item.cgst_rate + item.sgst_rate if same else None
    return False, None


# --- A bill entered more than once --------------------------------------------------------


def how_many_times(value: Decimal, whole: Decimal) -> int:
    """The nearest whole number."""
    return int((value / whole).to_integral_value(ROUND_HALF_UP)) if whole else 0


def one_set(items: Sequence[Item], times: int) -> list[Item]:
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
    return usable_hsn(item), *(rate or ZERO for rate in rates), *Amounts.of(item).each


# --- Matching -----------------------------------------------------------------------------


def only_pairs[T](
    invoices: Mapping[int, T],
    entries: Mapping[int, Entry],
    key_of: Callable[[T | Entry], Hashable | None],
    agree: Callable[[T, Entry], bool],
) -> list[tuple[int, int]]:
    """Pairs with the same key that agree, if neither could also pair with another."""
    by_key = defaultdict(list)
    for place, entry in entries.items():
        if key := key_of(entry):
            by_key[key].append(place)

    choices: dict[int, list[int]] = {}
    wanted_by: dict[int, int] = defaultdict(int)
    for place, invoice in invoices.items():
        fitting = [e for e in by_key.get(key_of(invoice), []) if agree(invoice, entries[e])]
        choices[place] = fitting
        for entry in fitting:
            wanted_by[entry] += 1
    return [
        (place, fitting[0])
        for place, fitting in choices.items()
        if len(fitting) == 1 and wanted_by[fitting[0]] == 1
    ]


def dates_outside(dates: Iterable[date | None], registers: Iterable[Sequence[Item]]) -> list[date]:
    """Those before the first or after the last date of every register."""
    spans = []
    for items in registers:
        if on := [item.date for item in items if item.date]:
            spans.append((min(on), max(on)))
    wanted = {one for one in dates if one}
    return sorted(d for d in wanted if not any(first <= d <= last for first, last in spans))
