"""Fills the whole inward side, step by step. Takes rows in and gives rows back."""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from app.inward.eligibility import Eligibility, answer_for, fill_eligibility
from app.inward.from_2b import Details, TwoBInvoice, fill_details
from app.inward.matching import Match, MatchKind, match_all
from app.inward.rows import Master, Row, make_rows
from app.inward.totals import Comparison, Totals, compare
from app.lists.blocked_credit import BlockedAnswer
from app.readers.register import Entry
from app.readers.register_lines import register_rate

type Identity = tuple[str, ...]


@dataclass(frozen=True)
class Choices:
    """What the client chose for an invoice. Kept when the claim is filled again."""

    match_removed: bool = False
    use_2b: bool = False


@dataclass(frozen=True)
class FilledInvoice:
    source: TwoBInvoice
    identity: Identity
    details: Details
    rows: tuple[tuple[Row, Eligibility], ...]
    match: MatchKind | None = None
    register_number: str = ""
    register_value: Decimal | None = None
    register_tax: Decimal | None = None
    totals: Totals | None = None
    old_rates: tuple[Decimal | None, ...] = ()  # the register's, if 2B's rate replaced them


@dataclass(frozen=True)
class Filled:
    invoices: tuple[FilledInvoice, ...]
    unused: tuple[Entry, ...]  # in the register but not in 2B


def identities(invoices: Sequence[TwoBInvoice]) -> list[Identity]:
    """Each invoice's own identity. If one comes twice, the second is numbered 2."""
    seen: Counter = Counter()
    result = []
    for invoice in invoices:
        seen[invoice.identity] += 1
        result.append((*invoice.identity, str(seen[invoice.identity])))
    return result


def fill_all(
    invoices: Sequence[TwoBInvoice],
    entries: Sequence[Entry],
    master: Master,
    answers: Mapping[str, BlockedAnswer],
    choices: Mapping[Identity, Choices] | None = None,
) -> Filled:
    """The invoices must be in the order of 1A, and the entries in a fixed order."""
    choices = choices or {}
    names = identities(invoices)
    chosen = [choices.get(identity, Choices()) for identity in names]
    leave = {place for place, one in enumerate(chosen) if one.match_removed}
    matches = match_all(invoices, entries, leave)
    filled = [
        _fill_one(invoice, names[place], matches.found.get(place), chosen[place], master, answers)
        for place, invoice in enumerate(invoices)
    ]
    return Filled(tuple(filled), tuple(matches.unused))


def _fill_one(
    invoice: TwoBInvoice,
    identity: Identity,
    match: Match | None,
    chosen: Choices,
    master: Master,
    answers: Mapping[str, BlockedAnswer],
) -> FilledInvoice:
    comparison = match and compare(invoice, match.entry, match.amounts, use_2b=chosen.use_2b)
    rows = make_rows(invoice, match, comparison, master)
    with_eligibility = tuple(
        (
            row,
            fill_eligibility(
                invoice,
                row.total_tax,
                *answer_for(row.hsn, invoice.rate_date, answers),
                only_row=len(rows) == 1,
            ),
        )
        for row in rows
    )
    if match is None:
        return FilledInvoice(invoice, identity, fill_details(invoice), with_eligibility)
    return FilledInvoice(
        invoice,
        identity,
        fill_details(invoice),
        with_eligibility,
        match=match.kind,
        register_number=match.entry.number,
        register_value=match.amounts.value,
        register_tax=match.amounts.tax,
        totals=comparison.result,
        old_rates=_old_rates(match, comparison),
    )


def _old_rates(match: Match, comparison: Comparison) -> tuple[Decimal | None, ...]:
    """The different rates 2B's rate replaced, lowest first. None means an item had no rate."""
    if comparison.result is not Totals.RATE_FROM_2B:
        return ()
    rates = {register_rate(item)[1] for item in match.entry.items}
    if rates == {comparison.rate}:
        return ()  # the rate was right, and only the tax was wrong
    return tuple(sorted(rates, key=lambda rate: (rate is not None, rate or 0)))
