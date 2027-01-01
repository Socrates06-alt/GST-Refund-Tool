"""Step 8, B2C-Small: one document for the whole claim, as GSTR-1 gives only totals."""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.core.amounts import Amounts, made_equal, total
from app.core.money import agree
from app.outward.from_gstr1 import Part, parts_of
from app.outward.hsn import Hsns
from app.outward.rows import Group, Row, group_lines, make_row, whole_row
from app.outward.totals import Line, line_rate, taxes_at
from app.readers.gstr1 import RateLine
from app.readers.register import Item


@dataclass(frozen=True)
class Small:
    rows: tuple[Row, ...]
    used: tuple[Item, ...]  # the register's lines in them


def small_parts(totals: Iterable[RateLine]) -> tuple[Part, ...]:
    """GSTR-1's totals at each rate, for the whole claim. 1A has no place for what's at 0%."""
    return tuple(
        part
        for part in parts_of(totals)
        if part.rate != 0 and (part.amounts != Amounts() or not part.has_value)
    )


def fill_small(parts: Sequence[Part], items: Sequence[Item], hsns: Hsns) -> Small:
    """The items are the lines without a GSTIN that no invoice used.

    Those at a rate that isn't in GSTR-1 aren't used, as nothing outside GSTR-1 goes into 1A.
    """
    rates = [part.rate for part in parts if part.rate is not None]
    at_rate: dict[Decimal, list[Line]] = defaultdict(list)
    for item in items:
        rate = line_rate(item, rates)
        at_rate[rate].append(Line(item, rate))
    rows, used = [], []
    for part in parts:
        lines = at_rate.get(part.rate, [])
        if part.amounts.value < 0 or not lines:
            rows.append(whole_row(part))  # below zero, it can only be left out
            continue
        rows += _rows_at(part, group_lines(lines, hsns))
        used += [line.item for line in lines]
    return Small(tuple(rows), tuple(used))


def _rows_at(part: Part, groups: Sequence[Group]) -> list[Row]:
    """The sales to other states and within the state are in one row, so each has its own heads."""
    register = total(group.amounts for group in groups)
    settled = agree(register.value, part.amounts.value)
    if settled and len(groups) == 1:
        return [whole_row(part, groups[0])]
    same_heads = register.agrees_with(part.amounts) or not settled
    amounts = [
        taxes_at(
            group.amounts.value,
            part.rate,
            group.amounts if same_heads and group.amounts.tax else part.amounts,
        )
        for group in groups
    ]
    if settled:
        amounts = made_equal(amounts, part.amounts)
    cess = part.cess if len(groups) == 1 else None
    return [make_row(group, one, cess) for group, one in zip(groups, amounts, strict=True)]
