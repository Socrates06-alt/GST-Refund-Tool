"""Steps 5 and 6: the HSN, rate and category of each item, and the rows they make."""

from collections import defaultdict
from collections.abc import Hashable, Iterable, Sequence
from dataclasses import dataclass, field, replace
from decimal import Decimal

from app.core.category import Category
from app.core.hsn import check_hsn, is_service
from app.core.money import add_up, tax_at, to_paisa
from app.core.source import Source
from app.inward.amounts import Amounts, total
from app.inward.from_2b import TwoBInvoice
from app.inward.matching import Match
from app.inward.totals import TWICE, Comparison, Totals
from app.lists.gst_rates import rate_from_tax
from app.readers.master import MasterRow
from app.readers.register import Item

FIXED_ASSET = "fixed asset"


class Master:
    """The rows of the client's master that can be used."""

    def __init__(self, rows: Iterable[MasterRow]) -> None:
        self._categories: dict[tuple[str, str], str] = {}
        self._hsns: dict[str, set[str]] = defaultdict(set)
        for row in rows:
            self._categories[row.gstin, row.hsn] = row.category
            self._hsns[row.gstin].add(row.hsn)

    def category(self, gstin: str, hsn: str) -> str:
        return self._categories.get((gstin, hsn), "")

    def hsns(self, gstin: str) -> list[str]:
        """If there's more than one, they're offered as choices."""
        return sorted(self._hsns.get(gstin, ()))


@dataclass(frozen=True)
class Row:
    """One 1A row. Taxes that don't apply are blank, not 0."""

    hsn: str
    rate: Decimal | None
    category: str
    value: Decimal | None
    igst: Decimal | None
    cgst: Decimal | None
    sgst: Decimal | None
    cess: Decimal | None
    total_tax: Decimal
    items: tuple[str, ...] = ()  # names in the register, to help the client
    fixed_asset: bool = False  # the item's Stock Group in the register
    sources: dict[str, Source] = field(default_factory=dict)


@dataclass(frozen=True)
class _Part:
    """An item, or several joined into one row."""

    hsn: str
    rate: Decimal | None
    category: str
    amounts: Amounts
    items: tuple[str, ...]
    sources: dict[str, Source]
    fixed_asset: bool = False

    @property
    def key(self) -> Hashable:
        """Two items without an HSN are the same only if they have the same name."""
        return self.hsn or self.items, self.rate, self.category


def register_rate(item: Item) -> tuple[bool, Decimal | None]:
    """Whether the register gives a rate, and the rate. If CGST and SGST differ, it's blank."""
    if item.igst_rate:
        return True, item.igst_rate
    if item.cgst_rate or item.sgst_rate:
        same = item.cgst_rate == item.sgst_rate
        return True, item.cgst_rate + item.sgst_rate if same else None
    return False, None


def calculate_rate(value: Decimal, tax: Decimal, invoice: TwoBInvoice) -> Decimal | None:
    """A rate in the GST list if the tax agrees with one. Otherwise as it works out."""
    if value <= 0 or tax <= 0:
        return None
    listed = rate_from_tax(value, tax, invoice.rate_date, is_note=invoice.is_note)
    return listed if listed is not None else to_paisa(tax * 100 / value)


def find_hsn(hsn: str, gstin: str, master: Master) -> tuple[str, Source | None]:
    if not check_hsn(hsn):
        return hsn, Source.REGISTER
    known = master.hsns(gstin)
    return (known[0], Source.MASTER) if len(known) == 1 else ("", None)


def find_category(
    hsn: str, gstin: str, master: Master, *, fixed_asset: bool = False
) -> tuple[str, Source | None]:
    if not hsn:
        return "", None
    if is_service(hsn):
        return Category.INPUT_SERVICES, Source.RULE
    category = master.category(gstin, hsn)
    if category == Category.INPUTS and fixed_asset:
        return "", None  # the two disagree, so the client picks
    return category, Source.MASTER if category else None


def make_rows(
    invoice: TwoBInvoice, match: Match | None, comparison: Comparison | None, master: Master
) -> list[Row]:
    if match is None:
        return [_whole(invoice, _part_without_register(invoice, master))]
    parts = _join(_read_items(invoice, match, comparison, master))
    if len(parts) == 1:
        return [_whole(invoice, parts[0])]
    return _split(invoice, parts, comparison)


def _part_without_register(invoice: TwoBInvoice, master: Master) -> _Part:
    gstin = invoice.document.gstin
    hsn, hsn_from = find_hsn("", gstin, master)
    category, category_from = find_category(hsn, gstin, master)
    rate = calculate_rate(invoice.amounts.value, invoice.amounts.tax, invoice)
    sources = _sources(hsn=hsn_from, rate=rate and Source.CALCULATED, category=category_from)
    return _Part(hsn, rate, category, invoice.amounts, (), sources)


def _read_items(
    invoice: TwoBInvoice, match: Match, comparison: Comparison, master: Master
) -> list[_Part]:
    items, gstin = match.entry.items, invoice.document.gstin
    turned = match.amounts != Amounts.of(*items)  # a note entered with minus signs
    parts = []
    for item in items:
        amounts = Amounts.of(item).times(Decimal(-1 if turned else 1))
        if comparison.result is Totals.RATE_FROM_2B:
            rate, rate_from = comparison.rate, Source.TWO_B
        else:
            given, rate = register_rate(item)
            rate_from = Source.REGISTER if given else Source.CALCULATED
            if not given:
                of = invoice.amounts if len(items) == 1 else amounts
                rate = calculate_rate(of.value, of.tax, invoice)
        hsn, hsn_from = find_hsn(item.hsn, gstin, master)
        fixed_asset = item.group.lower().startswith(FIXED_ASSET)
        category, category_from = find_category(hsn, gstin, master, fixed_asset=fixed_asset)
        sources = _sources(
            hsn=hsn_from, rate=rate_from if rate is not None else None, category=category_from
        )
        parts.append(_Part(hsn, rate, category, amounts, (item.item,), sources, fixed_asset))
    return parts


def _join(parts: Sequence[_Part]) -> list[_Part]:
    """Items with the same HSN, rate and category become one, in the order they come."""
    groups: dict[Hashable, list[_Part]] = {}
    for part in parts:
        groups.setdefault(part.key, []).append(part)
    return [
        replace(
            group[0],
            amounts=total(part.amounts for part in group),
            items=tuple(dict.fromkeys(name for part in group for name in part.items if name)),
            fixed_asset=any(part.fixed_asset for part in group),
        )
        for group in groups.values()
    ]


def _whole(invoice: TwoBInvoice, part: _Part) -> Row:
    """One row has 2B's amounts as they are."""
    return _row(
        part,
        invoice.amounts,
        invoice.cess,
        Source.TWO_B,
        has_value=invoice.document.value is not None,
    )


def _split(invoice: TwoBInvoice, parts: Sequence[_Part], comparison: Comparison) -> list[Row]:
    """Several rows have the register's amounts, made to equal 2B exactly.

    If they don't add up to 2B, they stay as they are, for the client to correct. Cess is left
    for the client to type, as the register doesn't show whose it is.
    """
    amounts = [part.amounts for part in parts]
    tax_from = Source.REGISTER
    if comparison.confirmed:
        amounts = [one.times(1 / TWICE) for one in amounts]
    if comparison.result is Totals.RATE_FROM_2B:
        # As one tax for now. The next step gives it the same heads as 2B
        amounts = [Amounts(one.value, igst=tax_at(one.value, comparison.rate)) for one in amounts]
        tax_from = Source.CALCULATED
    if comparison.settled:
        amounts = equal_2b([as_in_2b(one, invoice.amounts) for one in amounts], invoice.amounts)
    return [
        _row(part, one, None, Source.REGISTER, tax_from=tax_from)
        for part, one in zip(parts, amounts, strict=True)
    ]


def as_in_2b(one: Amounts, two_b: Amounts) -> Amounts:
    """The same tax, as IGST or as CGST and SGST, whichever 2B has."""
    if two_b.igst and not (two_b.cgst or two_b.sgst):
        return Amounts(one.value, igst=one.tax)
    if not two_b.igst and one.igst:
        return Amounts(one.value, cgst=one.tax / 2, sgst=one.tax / 2)
    return one


def equal_2b(amounts: Sequence[Amounts], two_b: Amounts) -> list[Amounts]:
    """Rounds each row. What's left over goes to the largest, or the first of the largest."""
    rounded = [Amounts(*map(to_paisa, one.each)) for one in amounts]
    largest = max(range(len(rounded)), key=lambda place: rounded[place].value)
    left_over = two_b.minus(total(rounded))
    rounded[largest] = rounded[largest].plus(left_over)
    return rounded


def _row(
    part: _Part,
    amounts: Amounts,
    cess: Decimal | None,
    amounts_from: Source,
    *,
    tax_from: Source | None = None,
    has_value: bool = True,
) -> Row:
    taxes = {"igst": amounts.igst, "cgst": amounts.cgst, "sgst": amounts.sgst, "cess": cess}
    taxes = {name: to_paisa(amount) if amount else None for name, amount in taxes.items()}
    filled = {name: tax_from or amounts_from for name, amount in taxes.items() if amount}
    return Row(
        hsn=part.hsn,
        rate=part.rate,
        category=part.category,
        value=to_paisa(amounts.value) if has_value else None,
        **taxes,
        total_tax=add_up(*taxes.values()),
        items=part.items,
        fixed_asset=part.fixed_asset,
        sources=part.sources
        | _sources(value=amounts_from if has_value else None, total_tax=Source.CALCULATED)
        | filled,
    )


def _sources(**sources: Source | None) -> dict[str, Source]:
    return {name: source for name, source in sources.items() if source}
