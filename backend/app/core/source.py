from enum import StrEnum


class Source(StrEnum):
    """Where a value in 1A came from. Kept for every filled cell."""

    TWO_B = "2B"
    GSTR_1 = "GSTR-1"
    REGISTER = "Register"
    MASTER = "Master"
    CALCULATED = "Calculated"
    SAVED_ANSWER = "Saved answer"
    RULE = "Rule"  # such as SAC 99 is always Input Services
    TYPED = "Typed"
