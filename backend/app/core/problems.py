"""What can be wrong with a single value. The wording the client reads is added later."""

from enum import StrEnum


class Problem(StrEnum):
    MISSING = "missing"
    INVALID = "invalid"
    MISTYPED = "mistyped"
    TOO_LONG = "too long"
    SYMBOL = "symbol not allowed"
    MINUS = "minus"


class Unreadable(ValueError):
    """The cell has something in it, but not what the column needs."""
