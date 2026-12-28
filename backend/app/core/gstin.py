"""GSTIN: format and check digit."""

import re

from app.core.problems import Problem
from app.core.text import clean_text

_FORMAT = re.compile(r"[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z][Z1-9A-J][0-9A-Z]")
_CHARACTERS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def clean_gstin(value: object) -> str:
    return clean_text(value).replace(" ", "").upper()


def check_digit(first_14: str) -> str:
    """The 15th character that the first 14 lead to."""
    total = 0
    for place, character in enumerate(first_14):
        product = _CHARACTERS.index(character) * (1 + place % 2)
        total += product // 36 + product % 36
    return _CHARACTERS[-total % 36]


def check_gstin(gstin: str) -> Problem | None:
    if not gstin:
        return Problem.MISSING
    if not _FORMAT.fullmatch(gstin):
        return Problem.INVALID
    if check_digit(gstin[:14]) != gstin[14]:
        return Problem.MISTYPED
    return None
