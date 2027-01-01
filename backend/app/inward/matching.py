"""Step 3, Match with the register.

Three rounds over all invoices, so a weaker match never takes an entry an exact one needs. An
entry is used once.
"""

from collections import defaultdict
from collections.abc import Container, Hashable, Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from enum import StrEnum

from app.core.amounts import Amounts
from app.core.document_number import loose_number
from app.inward.from_2b import TwoBInvoice
from app.readers.register import Entry, Item
from app.readers.register_lines import dates_outside, only_pairs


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
    use(MatchKind.LOOSE, only_pairs(free_invoices, free_entries, _loose_key, _agree))
    use(MatchKind.CLOSE, only_pairs(free_invoices, free_entries, _close_key, _agree))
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
    """2B's dates that no register has."""
    return dates_outside((invoice.document.date for invoice in invoices), registers)
