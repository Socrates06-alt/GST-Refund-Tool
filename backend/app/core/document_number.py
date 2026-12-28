"""Invoice and note numbers."""

import re

from app.core.problems import Problem
from app.core.text import clean_text

MAX_LENGTH = 16

_ALLOWED = re.compile(r"[A-Za-z0-9/-]+")
_ONLY_ZEROS = re.compile(r"[0/-]*")
_PARTS = re.compile(r"[0-9]+|[A-Z]+")


def clean_number(value: object) -> str:
    return clean_text(value)


def check_number(number: str) -> Problem | None:
    if _ONLY_ZEROS.fullmatch(number):
        return Problem.MISSING
    if not _ALLOWED.fullmatch(number):
        return Problem.SYMBOL
    if len(number) > MAX_LENGTH:
        return Problem.TOO_LONG
    return None


def loose_number(number: str) -> str:
    """For matching: without symbols, spaces, capitals and zeros at the front of each number.

    SF/007/24-25 and sf-7-24 25 give the same result. So can two really different numbers, such
    as 1/23 and 12/3, so it's never enough alone. The amounts must agree too.
    """
    parts = _PARTS.findall(number.upper())
    return "".join(part.lstrip("0") or "0" for part in parts)
