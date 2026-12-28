"""HSNs to ask about under section 17(5). The rules are in 17(5)_list.md."""

from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from functools import cache

from app.lists.data_files import in_force, read_iso, read_rows


class BlockedAnswer(StrEnum):
    """Whether ITC is blocked under 17(5)."""

    NO = "No"
    YES = "Yes"
    PARTIALLY = "Partially"


@dataclass(frozen=True)
class BlockedItem:
    code: str
    item: str
    clause: str
    usually: str
    allowed_when: str
    start: date | None
    end: date | None


@cache
def all_items() -> tuple[BlockedItem, ...]:
    return tuple(
        BlockedItem(
            code=row["code"],
            item=row["item"],
            clause=row["clause"],
            usually=row["usually"],
            allowed_when=row["allowed when"],
            start=read_iso(row["from"]),
            end=read_iso(row["to"]),
        )
        for row in read_rows("blocked_credit.csv")
    )


def items_to_ask(hsn: str, on: date) -> tuple[BlockedItem, ...]:
    """The items to show with the 17(5) question. Empty means there's nothing to ask.

    If the HSN starts with more than one code, the longest is used. If the HSN is short and
    several codes start with it, all of them are given.
    """
    if not hsn:
        return ()
    items = [item for item in all_items() if in_force(item.start, item.end, on)]
    starts = [item for item in items if hsn.startswith(item.code)]
    if starts:
        longest = max(len(item.code) for item in starts)
        return tuple(item for item in starts if len(item.code) == longest)
    return tuple(item for item in items if item.code.startswith(hsn))
