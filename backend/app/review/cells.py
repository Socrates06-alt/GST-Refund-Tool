"""Reading what the client types in a cell, and writing it as they read it."""

from collections.abc import Callable
from datetime import date
from decimal import Decimal

from app.core.money import read_number, write_amount, write_rate
from app.core.source import Source
from app.core.text import clean_text

TAXES = ("igst", "cgst", "sgst", "cess")


class NotAnOption(ValueError):
    """The dropdown or the sheet doesn't have it, so a screen can't have sent it."""


def pick_from(*options: str) -> Callable[[object], str]:
    def read(value: object) -> str:
        text = clean_text(value)
        if text and text not in options:
            raise NotAnOption(f"not in the dropdown: {text}")
        return text

    return read


def read_rate(value: object) -> Decimal | None:
    return read_number(value.replace("%", "") if isinstance(value, str) else value)


def write(value: object, *, is_rate: bool = False) -> str:
    """1,23,456.00, 18 or 04-03-2025. Blank gives ""."""
    if value is None:
        return ""
    if isinstance(value, Decimal):
        return write_rate(value) if is_rate else write_amount(value)
    return value.strftime("%d-%m-%Y") if isinstance(value, date) else str(value)


# --- Changing one in the sheet ------------------------------------------------------------


def put(
    target: object, name: str, value: object, source: Source | None, unreadable: str = ""
) -> None:
    setattr(target, name, value)
    target.sources = with_value(target.sources, name, source)
    target.unreadable = with_value(target.unreadable, name, unreadable)


def with_value(values: dict, name: str, value: object) -> dict:
    """A new dictionary, as the old one may be kept for Undo."""
    kept = {key: old for key, old in values.items() if key != name}
    return kept | {name: value} if value else kept
