"""An invoice being worked on, as plain text and numbers for Undo, and back."""

from dataclasses import asdict, fields
from datetime import date
from decimal import Decimal
from functools import cache

from app.review.side import Tables

NOT_SAVED = ("rows", "document")  # the rows have their own table, and the document its own


@cache
def names_of(kind: type) -> tuple[str, ...]:
    """The fields that are also columns."""
    return tuple(each.name for each in fields(kind) if each.name not in NOT_SAVED)


def to_saved(invoice: object) -> dict:
    return {name: _plain(getattr(invoice, name)) for name in names_of(type(invoice))} | {
        "rows": [{name: _plain(value) for name, value in asdict(r).items()} for r in invoice.rows]
    }


def from_saved(tables: Tables, saved: dict) -> object:
    values = {name: _read(tables.invoice, name, value) for name, value in saved.items()}
    values["rows"] = [
        tables.row(**{name: _read(tables.row, name, value) for name, value in row.items()})
        for row in saved["rows"]
    ]
    return tables.invoice(**values)


def _plain(value: object) -> object:
    return str(value) if isinstance(value, Decimal | date) else value


@cache
def _types(kind: type) -> dict[str, object]:
    return {each.name: each.type for each in fields(kind)}


def _read(kind: type, name: str, value: object) -> object:
    if value is None:
        return None
    wanted = _types(kind)[name]
    if wanted == Decimal | None:
        return Decimal(value)
    return date.fromisoformat(value) if wanted == date | None else value
