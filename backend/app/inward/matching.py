"""Step 3, Match with the register.

Three rounds over all invoices, so a weaker match never takes an entry an exact one needs. An
entry is used once.
"""

from collections import defaultdict
from collections.abc import Callable, Container, Hashable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.core.document_number import loose_number
from app.inward.amounts import Amounts
from app.inward.from_2b import TwoBInvoice
from app.readers.register import Entry, Item


class MatchKind(StrEnum):
    EXACT = "Exact"
    LOOSE = "Loose"
    CLOSE = "Close"


@dataclass(frozen=True)
class Match:
    kind: MatchKind
    entry: Entry
    amounts: Amounts


@dataclass
class Matches:
    found: dict[int, Match] = field(default_factory=dict)  # by the invoice's place in the list
    unused: list[Entry] = field(default_factory=list)


def entry_amounts(entry: Entry, *, is_note: bool) -> Amounts:
    """For a note, a minus sign in the register is ignored."""
    amounts = Amounts.of(*entry.items)
    return amounts.times(Decimal(-1)) if is_note and amounts.value < 0 else amounts


def match_all(
    invoices: Sequence[TwoBInvoice], entries: Sequence[Entry], leave: Container[int] = ()
) -> Matches:
    """The entries must have a GSTIN. Those without one can never match.

    The invoices to leave are those whose match the client removed.
    """
    result = Matches()
    free_invoices = {i: invoice for i, invoice in enumerate(invoices) if i not in leave}
    free_entries = dict(enumerate(entries))

    def use(kind: MatchKind, pairs: Iterable[tuple[int, int]]) -> None:
        for i, e in pairs:
            invoice, entry = free_invoices.pop(i), free_entries.pop(e)
            amounts = entry_amounts(entry, is_note=invoice.is_note)
            result.found[i] = Match(kind, entry, amounts)

    use(MatchKind.EXACT, _exact(free_invoices, free_entries))
    use(MatchKind.LOOSE, _only_pairs(free_invoices, free_entries, _loose_key))
    use(MatchKind.CLOSE, _only_pairs(free_invoices, free_entries, _close_key))
    result.unused = list(free_entries.values())
    return result


def _agree(invoice: TwoBInvoice, entry: Entry) -> bool:
    return invoice.amounts.agrees_with(entry_amounts(entry, is_note=invoice.is_note))


def _exact(invoices: dict[int, TwoBInvoice], entries: dict[int, Entry]) -> list[tuple[int, int]]:
    """An invoice needs only the number. A note's amounts must agree too.

    If several want one entry, an invoice comes before a note, and one whose amounts agree
    before one whose amounts don't.
    """
    by_key = {(e.gstin, e.number, e.year): place for place, e in entries.items() if e.number}
    wanted: dict[int, list[tuple[bool, bool, int]]] = defaultdict(list)
    for place, invoice in invoices.items():
        document = invoice.document
        entry = by_key.get((document.gstin, document.number, invoice.year))
        if entry is None:
            continue
        agrees = _agree(invoice, entries[entry])
        if agrees or not invoice.is_note:
            wanted[entry].append((invoice.is_note, not agrees, place))
    return [(min(places)[-1], entry) for entry, places in wanted.items()]


def _only_pairs(
    invoices: dict[int, TwoBInvoice],
    entries: dict[int, Entry],
    key_of: Callable[[TwoBInvoice | Entry], Hashable | None],
) -> list[tuple[int, int]]:
    """Pairs with the same key and amounts, if neither could also pair with another."""
    by_key = defaultdict(list)
    for place, entry in entries.items():
        if key := key_of(entry):
            by_key[key].append(place)

    choices: dict[int, list[int]] = {}
    wanted_by: dict[int, int] = defaultdict(int)
    for place, invoice in invoices.items():
        fitting = [e for e in by_key.get(key_of(invoice), []) if _agree(invoice, entries[e])]
        choices[place] = fitting
        for entry in fitting:
            wanted_by[entry] += 1
    return [
        (place, fitting[0])
        for place, fitting in choices.items()
        if len(fitting) == 1 and wanted_by[fitting[0]] == 1
    ]


def _parts(one: TwoBInvoice | Entry) -> tuple[str, str, str, date | None]:
    source = one if isinstance(one, Entry) else one.document
    return source.gstin, source.number, one.year, source.date


def _loose_key(one: TwoBInvoice | Entry) -> Hashable | None:
    gstin, number, year, _ = _parts(one)
    loose = loose_number(number)
    return (gstin, loose, year) if gstin and loose and year else None


def _close_key(one: TwoBInvoice | Entry) -> Hashable | None:
    gstin, _, _, on = _parts(one)
    return (gstin, on) if gstin and on else None


def dates_not_covered(
    invoices: Iterable[TwoBInvoice], registers: Iterable[Sequence[Item]]
) -> list[date]:
    """2B dates before the first or after the last invoice date of every register."""
    spans = []
    for items in registers:
        if dates := [item.date for item in items if item.date]:
            spans.append((min(dates), max(dates)))
    on = {invoice.document.date for invoice in invoices if invoice.document.date}
    return sorted(d for d in on if not any(first <= d <= last for first, last in spans))
