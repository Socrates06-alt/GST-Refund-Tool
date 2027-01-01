"""Step 4, Match each invoice with the sales register. Notes aren't in it."""

from collections import defaultdict
from collections.abc import Container, Hashable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum

from app.core.amounts import Amounts
from app.core.document_number import loose_number
from app.outward.from_gstr1 import Sale
from app.outward.totals import taxed
from app.readers.register import Entry
from app.readers.register_lines import only_pairs


class MatchKind(StrEnum):
    EXACT = "Exact"
    CLOSE = "Close"


@dataclass(frozen=True)
class Match:
    kind: MatchKind
    entry: Entry


def match_all(
    sales: Sequence[Sale], entries: Sequence[Entry], leave: Container[int] = ()
) -> dict[int, Match]:
    """By the place in the list. Two rounds, so a close match never takes an entry an exact one
    needs. Each entry is used once.

    Those to leave are the ones whose match the client removed.
    """
    found: dict[int, Match] = {}
    free_sales = {i: s for i, s in enumerate(sales) if not s.is_note and i not in leave}
    free_entries = dict(enumerate(entries))

    def use(kind: MatchKind, pairs: Iterable[tuple[int, int]]) -> None:
        for place, entry in pairs:
            del free_sales[place]
            found[place] = Match(kind, free_entries.pop(entry))

    use(MatchKind.EXACT, _exact(free_sales, free_entries))
    use(MatchKind.CLOSE, only_pairs(free_sales, free_entries, _close_key, _agree))
    return found


def _exact(sales: Mapping[int, Sale], entries: Mapping[int, Entry]) -> list[tuple[int, int]]:
    """Needs only the number and the year, as the client gives each number once.

    If GSTR-1 has the same number twice, the one whose amounts agree comes first.
    """
    by_key = {(entry.number, entry.year): place for place, entry in entries.items()}
    wanted: dict[int, list[tuple[bool, int]]] = defaultdict(list)
    for place, sale in sales.items():
        entry = by_key.get((sale.document.number, sale.year))
        if entry is not None:
            wanted[entry].append((not _agree(sale, entries[entry]), place))
    return [(min(places)[-1], entry) for entry, places in wanted.items()]


def _close_key(one: Sale | Entry) -> Hashable | None:
    """A sale without a GSTIN pairs only with an entry without one."""
    source = one if isinstance(one, Entry) else one.document
    loose = loose_number(source.number)
    return (source.gstin, loose, one.year) if loose and one.year else None


def _agree(sale: Sale, entry: Entry) -> bool:
    """GSTR-1 may leave out what's at 0%, so the register is tried without it too."""
    return any(
        sale.whole.agrees_with(Amounts.of(*items)) for items in (entry.items, taxed(entry.items))
    )
