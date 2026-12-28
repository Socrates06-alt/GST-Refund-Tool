"""Amounts, exact to the paisa."""

import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from app.core.problems import Problem, Unreadable
from app.core.text import clean_text

ZERO = Decimal("0.00")
PAISA = Decimal("0.01")
ALLOWANCE = Decimal("1.00")
MAX_DIGITS = 15

_NUMBER = re.compile(r"[+-]?([0-9]+\.?[0-9]*|\.[0-9]+)(E[+-]?[0-9]{1,2})?", re.IGNORECASE)


def to_paisa(amount: Decimal) -> Decimal:
    """Rounded to 2 decimals. Half a paisa goes up."""
    return amount.quantize(PAISA, rounding=ROUND_HALF_UP)


def read_number(value: object) -> Decimal | None:
    """A number as it is, such as a rate. Blank gives None."""
    if isinstance(value, bool):
        raise Unreadable(value)
    # A number from Excel is read through its text, so 0.1 stays 0.1
    text = str(value) if isinstance(value, int | float | Decimal) else clean_text(value)
    text = text.replace(",", "").replace("₹", "").replace(" ", "")
    if not text:
        return None
    if not _NUMBER.fullmatch(text):
        raise Unreadable(value)
    return Decimal(text)


def read_amount(value: object) -> Decimal | None:
    """An amount rounded to 2 decimals. Blank gives None, not 0."""
    number = read_number(value)
    try:
        return None if number is None else to_paisa(number)
    except InvalidOperation:  # far more digits than any amount
        raise Unreadable(value) from None


def write_amount(amount: Decimal) -> str:
    """As the client reads it: 1,23,456.00."""
    whole, paise = f"{abs(amount):.2f}".split(".")
    front, last_three = whole[:-3], whole[-3:]
    pairs = [front[max(end - 2, 0) : end] for end in range(len(front), 0, -2)][::-1]
    return f"{'-' if amount < 0 else ''}{','.join([*pairs, last_three])}.{paise}"


def write_rate(rate: Decimal) -> str:
    """18, not 18.00."""
    return f"{rate.normalize():f}"


def check_amount(amount: Decimal | None) -> Problem | None:
    if amount is None:
        return Problem.MISSING
    if amount < 0:
        return Problem.MINUS
    if amount >= Decimal(10) ** MAX_DIGITS:
        return Problem.TOO_LONG
    return None


def add_up(*amounts: Decimal | None) -> Decimal:
    """The total. Blanks count as 0."""
    return sum((amount for amount in amounts if amount is not None), ZERO)


def agree(first: Decimal, second: Decimal) -> bool:
    """Equal within ₹1.

    Not for the checks the utility does to the paisa: Total Tax Paid, eligible ITC against it,
    and tax against taxable value. Those compare amounts directly.
    """
    return abs(first - second) <= ALLOWANCE


def tax_at(value: Decimal, rate: Decimal) -> Decimal:
    """Tax on a value, not rounded, so nothing is lost before it's compared or split."""
    return value * rate / 100
