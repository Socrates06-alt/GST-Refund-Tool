"""Step 6, Get the HSN of each line of the register."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from app.core.source import Source
from app.readers.register import Item
from app.readers.register_lines import item_key, usable_hsn

NOT_A_GROUP = "primary"  # what Tally shows for an item without a stock group


@dataclass(frozen=True)
class FoundHsn:
    hsn: str = ""
    source: Source | None = None
    options: tuple[str, ...] = ()  # if the same item has several


class Hsns:
    """What the client's own list, and the lines of their sales registers, have for an item."""

    def __init__(
        self, saved: Mapping[str, str] | None = None, lines: Iterable[tuple[str, str]] = ()
    ) -> None:
        """Saved are by the item's key. Lines are the items' names with a usable HSN."""
        self._saved = saved or {}
        self._in_registers: dict[str, set[str]] = {}
        for name, hsn in lines:
            self._in_registers.setdefault(item_key(name), set()).add(hsn)

    def find(self, item: Item) -> FoundHsn:
        if hsn := usable_hsn(item):
            return FoundHsn(hsn, Source.REGISTER)
        key = item_key(item.item)
        if not key:
            return FoundHsn()
        if hsn := self._saved.get(key):
            return FoundHsn(hsn, Source.SAVED_ANSWER)
        found = sorted(self._in_registers.get(key, ()))
        if len(found) == 1:
            return FoundHsn(found[0], Source.REGISTER)
        return FoundHsn(options=tuple(found))


def stock_group(item: Item) -> str:
    """Blank if it has none, so it's never used for a suggestion."""
    return "" if item_key(item.group) == NOT_A_GROUP else item.group
