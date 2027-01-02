"""Splits an invoice that isn't in the register into two rows, from 2B's totals.

2B gives the total value and the total tax. If the bill has exactly two rates, only one split of the
value gives that tax.
"""

from dataclasses import dataclass
from decimal import Decimal

from app.core.amounts import Amounts, made_equal
from app.core.money import PAISA, agree, tax_at, to_paisa
from app.inward.review.sheet import SheetInvoice
from app.lists.gst_rates import rates_on

RUPEE = Decimal(1)
CLOSE = 2 * PAISA  # CGST and SGST are each rounded on the bill


@dataclass(frozen=True)
class RatesToPick:
    """One of the two is below what the whole invoice comes to, and the other above it."""

    lower: tuple[Decimal, ...]
    higher: tuple[Decimal, ...]


def is_not_in_register(invoice: SheetInvoice) -> bool:
    """Only if it's sure. A note can be there with other amounts, and a match can be removed."""
    return not (invoice.match or invoice.match_removed or invoice.two_b.is_note)


def rates_to_split(invoice: SheetInvoice) -> RatesToPick | None:
    """None if 2B's totals can't be split. With cess they can't, as either item can have it."""
    two_b = invoice.two_b
    if two_b is None or len(invoice.rows) != 1 or not is_not_in_register(invoice):
        return None
    whole = two_b.amounts
    one_kind = not (whole.igst and (whole.cgst or whole.sgst)) and agree(whole.cgst, whole.sgst)
    if two_b.cess or not one_kind or whole.value <= 0 or whole.tax <= 0:
        return None
    rates = rates_on(invoice.rate_date)
    comes_to = whole.tax / whole.value * 100
    lower = tuple(rate for rate in rates if rate < comes_to)
    higher = tuple(rate for rate in rates if rate > comes_to)
    return RatesToPick(lower, higher) if lower and higher else None


def split_amounts(whole: Amounts, lower: Decimal, higher: Decimal) -> list[Amounts]:
    """The value and taxes at each rate. Together they're exactly the whole."""
    exact = (whole.tax - tax_at(whole.value, lower)) * 100 / (higher - lower)

    def taxes(value: Decimal) -> list[Decimal]:
        return [tax_at(whole.value - value, lower), tax_at(value, higher)]

    # The tax was rounded, so the value can be a few paise off. Whole rupees are used if they fit
    value = to_paisa(exact)
    rupees = exact.quantize(RUPEE)
    if 0 < rupees < whole.value and abs(sum(taxes(rupees)) - whole.tax) <= CLOSE:
        value = to_paisa(rupees)
    parts = [
        Amounts(each, igst=tax) if whole.igst else Amounts(each, cgst=tax / 2, sgst=tax / 2)
        for each, tax in zip((whole.value - value, value), taxes(value), strict=True)
    ]
    return made_equal(parts, whole)
