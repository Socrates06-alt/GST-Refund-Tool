"""Step 7, Make the rows: one for each HSN and tax rate of a document."""

from collections.abc import Hashable, Iterable, Sequence
from dataclasses import dataclass, field
from decimal import Decimal

from app.core.amounts import Amounts, made_equal
from app.core.money import add_up, to_paisa
from app.core.source import Source
from app.outward.from_gstr1 import Part, Sale
from app.outward.hsn import FoundHsn, Hsns, stock_group
from app.outward.totals import Comparison, Line, part_at, taxes_at
from app.readers.register import Item
from app.readers.register_lines import item_key


@dataclass(frozen=True)
class Row:
    """One 1A row. Taxes that don't apply are blank, not 0."""

    hsn: str = ""
    rate: Decimal | None = None
    value: Decimal | None = None
    igst: Decimal | None = None
    cgst: Decimal | None = None
    sgst: Decimal | None = None
    cess: Decimal | None = None
    items: tuple[str, ...] = ()
    groups: tuple[str, ...] = ()
    hsn_options: tuple[str, ...] = ()
    sources: dict[str, Source] = field(default_factory=dict)


@dataclass(frozen=True)
class Group:
    """The lines that become one row."""

    rate: Decimal | None
    found: FoundHsn
    items: tuple[Item, ...]

    @property
    def amounts(self) -> Amounts:
        return Amounts.of(*self.items)


def group_lines(lines: Iterable[Line], hsns: Hsns) -> list[Group]:
    """By HSN and rate, in the order they come. Without an HSN, only the same item is joined."""
    groups: dict[Hashable, list[Item]] = {}
    found_by: dict[Hashable, FoundHsn] = {}
    for line in lines:
        found = hsns.find(line.item)
        key = line.rate, found.hsn or ("no HSN", item_key(line.item.item))
        groups.setdefault(key, []).append(line.item)
        found_by.setdefault(key, found)
    made = [Group(key[0], found_by[key], tuple(items)) for key, items in groups.items()]
    # Something given free is on the bill at 0, and needs no row of its own
    return [group for group in made if any(group.amounts.each)] or made


def make_rows(sale: Sale, comparison: Comparison | None, hsns: Hsns) -> list[Row]:
    """Without the register, a row for each rate, with its HSN missing."""
    if comparison is None:
        return [whole_row(part) for part in sale.parts]
    groups = group_lines(comparison.lines, hsns)
    order = [part.rate for part in sale.parts]
    groups.sort(key=lambda group: order.index(group.rate) if group.rate in order else len(order))
    return [
        row
        for rate in dict.fromkeys(group.rate for group in groups)
        for row in _rows_at(
            [group for group in groups if group.rate == rate],
            part_at(sale.parts, rate) if rate is not None else None,
            settled=comparison.settled,
        )
    ]


def _rows_at(groups: Sequence[Group], part: Part | None, *, settled: bool) -> list[Row]:
    if part is None:  # the rate is unclear, and so is the tax
        return [make_row(group, Amounts(group.amounts.value)) for group in groups]
    if len(groups) == 1:
        if settled:
            return [whole_row(part, groups[0])]
        amounts = taxes_at(groups[0].amounts.value, part.rate, part.amounts)
        return [make_row(groups[0], amounts, part.cess)]
    amounts = [taxes_at(group.amounts.value, part.rate, part.amounts) for group in groups]
    if settled:
        amounts = made_equal(amounts, part.amounts)
    # Cess is left for the client, as the register doesn't show whose it is
    return [make_row(group, one) for group, one in zip(groups, amounts, strict=True)]


def whole_row(part: Part, group: Group | None = None) -> Row:
    """One row has GSTR-1's amounts as they are."""
    return make_row(
        group or Group(part.rate, FoundHsn(), ()),
        part.amounts,
        part.cess,
        Source.GSTR_1,
        tax_from=Source.GSTR_1,
        has_value=part.has_value,
    )


def make_row(
    group: Group,
    amounts: Amounts,
    cess: Decimal | None = None,
    value_from: Source = Source.REGISTER,
    *,
    tax_from: Source = Source.CALCULATED,
    has_value: bool = True,
) -> Row:
    taxes = {"igst": amounts.igst, "cgst": amounts.cgst, "sgst": amounts.sgst}
    taxes = {name: to_paisa(amount) or None for name, amount in taxes.items()}
    sources = {
        "hsn": group.found.source,
        "rate": Source.GSTR_1 if group.rate is not None else None,
        "value": value_from if has_value else None,
        **{name: tax_from for name, amount in taxes.items() if amount},
        "cess": Source.GSTR_1 if cess else None,
    }
    return Row(
        hsn=group.found.hsn,
        rate=group.rate,
        value=to_paisa(add_up(amounts.value)) if has_value else None,
        **taxes,
        cess=cess,
        items=_unique(item.item for item in group.items),
        groups=_unique(map(stock_group, group.items)),
        hsn_options=group.found.options,
        sources={name: source for name, source in sources.items() if source},
    )


def _unique(names: Iterable[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(name for name in names if name))
