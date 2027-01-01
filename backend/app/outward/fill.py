"""Fills the whole outward side, step by step. Takes rows in and gives rows back."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.core.amounts import Amounts
from app.core.dates import Month
from app.outward.b2c_small import fill_small
from app.outward.from_gstr1 import Part, Sale
from app.outward.hsn import Hsns
from app.outward.matching import Match, MatchKind, match_all
from app.outward.rows import Row, make_rows
from app.outward.totals import Totals, compare
from app.readers.register import Entry, Item, group_sales


@dataclass(frozen=True)
class FilledSale:
    sale: Sale
    rows: tuple[Row, ...]
    name: str = ""  # the buyer's, from the register
    match: MatchKind | None = None
    entry: Entry | None = None
    totals: Totals | None = None
    old_rates: tuple[Decimal, ...] = ()

    @property
    def register(self) -> Amounts | None:
        """What the register has for it, with any repeat."""
        return self.entry and Amounts.of(*self.entry.items)


@dataclass(frozen=True)
class Filled:
    sales: tuple[FilledSale, ...]
    small: tuple[Row, ...]  # B2C-Small, if GSTR-1 has any
    unused: tuple[Entry, ...]  # in the register but not in GSTR-1


def fill_all(
    sales: Sequence[Sale],
    small: Sequence[Part],
    items: Sequence[Item],
    hsns: Hsns,
    months: Collection[Month],
    leave: Collection[int] = (),
) -> Filled:
    """The sales must be in the order of 1A, and the items in a fixed order.

    Those to leave are the places of the sales whose match the client removed.
    """
    matches = match_all(sales, group_sales(items), leave)
    names = {item.gstin: item.party for item in reversed(items) if item.gstin and item.party}
    filled = tuple(
        _fill_one(sale, matches.get(place), hsns, names) for place, sale in enumerate(sales)
    )
    used = {id(item) for match in matches.values() for item in match.entry.items}
    rest = [item for item in items if id(item) not in used]
    walk_in = [i for i in rest if not i.gstin and i.date and Month.of(i.date) in months]
    of_small = fill_small(small, walk_in, hsns)
    used = {id(item) for item in of_small.used}
    rest = [item for item in rest if id(item) not in used]
    unnumbered = [Entry((item,)) for item in rest if not (item.number and item.date)]
    return Filled(filled, of_small.rows, (*group_sales(rest), *unnumbered))


def _fill_one(sale: Sale, match: Match | None, hsns: Hsns, names: dict[str, str]) -> FilledSale:
    name = names.get(sale.document.gstin, "")
    if match is None:
        return FilledSale(sale, tuple(make_rows(sale, None, hsns)), name)
    comparison = compare(sale, match.entry)
    return FilledSale(
        sale,
        tuple(make_rows(sale, comparison, hsns)),
        name or match.entry.items[0].party,
        match.kind,
        match.entry,
        comparison.result,
        comparison.old_rates,
    )
