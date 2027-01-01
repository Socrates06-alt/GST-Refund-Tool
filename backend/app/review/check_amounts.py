"""Checks a row's value and taxes. They're the same on both sides."""

from collections.abc import Collection, Iterable, Mapping
from decimal import Decimal
from typing import Protocol

from app.core.money import add_up, agree, check_amount, tax_at, write_amount, write_rate
from app.core.problems import Problem
from app.review.marks import Mark

FROM_BILL = "Type it from the bill"
NUMBERS_ONLY = "Type numbers only"


class HasTaxes(Protocol):
    value: Decimal | None
    rate: Decimal | None
    igst: Decimal | None
    cgst: Decimal | None
    sgst: Decimal | None
    unreadable: dict


def check_amounts(row: HasTaxes, names: Iterable[str], columns: Mapping[str, str]) -> list[Mark]:
    """Whether each is an amount 1A takes."""
    found = []
    for name in names:
        problem = check_amount(getattr(row, name))
        if name in row.unreadable:
            found.append(Mark(f"{columns[name]} invalid", NUMBERS_ONLY, name))
        elif problem is Problem.TOO_LONG:
            found.append(Mark("Amount too long", "Correct it from the bill", name))
        elif problem is Problem.MINUS:
            found.append(Mark("Minus amount", "Type it without the minus sign", name))
    return found


def tax_of(row: HasTaxes) -> Decimal:
    """Without cess."""
    return add_up(row.igst, row.cgst, row.sgst)


def check_value_and_taxes(
    row: HasTaxes,
    unclear: Collection[str],
    *,
    rate_is_right: bool,
    so: str,
    may_have_all: bool = False,
) -> list[Mark]:
    """Unclear are the amounts that already have an error.

    `so` is what it means for this side if there's no tax. Only B2C-Small may have all three taxes.
    """
    if {*unclear} & {"value", "igst", "cgst", "sgst"}:
        return []
    if row.value is None:
        return [Mark("Value missing", FROM_BILL, "value")]
    if row.igst and (row.cgst or row.sgst) and not may_have_all:
        return [Mark("IGST with CGST or SGST", "Remove the one that isn't on the bill", "igst")]
    line = "Type the tax from the bill, or leave the invoice out"
    if not tax_of(row):
        why = f"This row has no IGST, CGST or SGST, {so}"
        return [Mark("Tax missing", line, "igst", why)]
    if bool(row.cgst) != bool(row.sgst) or not (row.igst or row.cgst):
        there, blank = ("CGST", "SGST") if row.cgst else ("SGST", "CGST")
        why = f"This row has {there} but no {blank}. A sale within a state has both."
        return [Mark("Tax missing", line, blank.lower(), why)]

    tax, found, first_tax = tax_of(row), [], "igst" if row.igst else "cgst"
    if tax > row.value:  # to the paisa, as in the utility
        value = write_amount(row.value)
        why = f"The tax is {write_amount(tax)}, which is more than the value, {value}."
        found.append(Mark("Tax is more than value", "Correct them from the bill", "value", why))
    if not agree(row.cgst or 0, row.sgst or 0):
        cgst, sgst = write_amount(row.cgst or 0), write_amount(row.sgst or 0)
        why = (
            f"CGST is {cgst} and SGST is {sgst}. Each is half of the tax, so they must be the same."
        )
        line = "Correct them from the bill, or leave the invoice out"
        found.append(Mark("CGST and SGST differ", line, "cgst", why))
    elif rate_is_right and not agree(tax_at(row.value, row.rate), tax):
        at_rate = write_amount(tax_at(row.value, row.rate))
        why = (
            f"At {write_rate(row.rate)}%, the tax on {write_amount(row.value)} should be "
            f"{at_rate}. This row has {write_amount(tax)}."
        )
        line = "Correct the rate, the value or the tax from the bill"
        found.append(Mark("Tax doesn't match rate", line, first_tax, why))
    return found
