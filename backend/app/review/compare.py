"""Says how a document in 1A differs from the portal's file, on either side."""

from collections.abc import Sequence
from decimal import Decimal

from app.core.amounts import Amounts
from app.core.money import ZERO, add_up, agree, write_amount
from app.review.cells import TAXES


def differing(
    rows: Sequence, theirs: Amounts, their_cess: Decimal
) -> tuple[list[str], Amounts, Decimal]:
    """The columns that differ by more than ₹1, with what the rows add up to."""
    ours, cess = Amounts.of(*rows), add_up(*(row.cess for row in rows))
    pairs = zip(("value", *TAXES), (*ours.each, cess), (*theirs.each, their_cess), strict=True)
    return [name for name, a, b in pairs if not agree(a, b)], ours, cess


def say_difference(file: str, who_has: str, value: Decimal, tax: Decimal, theirs: Amounts) -> str:
    """Both amounts, and by how much they differ. The file is such as 2B."""
    differ = [
        f"the {name} is {write_amount(abs(less))} {'less' if less > 0 else 'more'}"
        for name, less in (("value", theirs.value - value), ("tax", theirs.tax - tax))
        if not agree(less, ZERO)
    ]
    if not differ:
        return (
            f"{who_has} the same value and tax as {file}, "
            f"but {file} has the tax as {heads_of(theirs)}."
        )
    return (
        f"{who_has} a value of {write_amount(value)} and tax of {write_amount(tax)}. "
        f"{file} has a value of {write_amount(theirs.value)} and tax of "
        f"{write_amount(theirs.tax)}. So {' and '.join(differ)}."
    )


def heads_of(amounts: Amounts) -> str:
    return "IGST" if amounts.igst else "CGST and SGST"


def say_cess(file: str, ours: Decimal, theirs: Decimal) -> str:
    return f"Cess is {write_amount(ours)} here and {write_amount(theirs)} in {file}."


def has_wrong_amounts(value: Decimal | None, amounts: Amounts) -> bool:
    """The file's own amounts have an error, such as CGST and SGST that differ."""
    return (
        value is None
        or min(amounts.each) < 0
        or not amounts.tax
        or amounts.tax > amounts.value
        or bool(amounts.igst and (amounts.cgst or amounts.sgst))
        or bool(amounts.cgst) != bool(amounts.sgst)
        or not agree(amounts.cgst, amounts.sgst)
    )
