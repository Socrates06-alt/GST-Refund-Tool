"""Reads the built-in lists, which are kept as data so a rate change needs no new code."""

import csv
from datetime import date
from importlib.resources import files


def read_rows(name: str) -> list[dict[str, str]]:
    source = files("app.lists").joinpath("data", name)
    with source.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def in_force(start: date | None, end: date | None, on: date) -> bool:
    """Whether a row of a list applies on a date. A blank date means no limit."""
    return (start is None or start <= on) and (end is None or on <= end)


def read_iso(text: str) -> date | None:
    return date.fromisoformat(text) if text else None
