"""When the bill and 2B differ: 1A has the one that claims less, and never more than 2B."""

from collections.abc import Sequence
from decimal import Decimal

from app.core.document_type import DocumentType
from app.core.money import ZERO, add_up, agree, to_paisa
from app.inward.from_2b import TwoBInvoice
from app.inward.review.columns import AMOUNTS
from app.inward.review.sheet import SheetInvoice
from app.review.cells import TAXES
from app.review.check_amounts import tax_of


def claims_more(two_b: TwoBInvoice, ours: Sequence[Decimal], theirs: Sequence[Decimal]) -> bool:
    """Any of these amounts would claim more than 2B, by more than ₹1.

    A credit note reduces the claim, so there it's an amount that's less than 2B.
    """
    is_credit = two_b.type is DocumentType.CREDIT_NOTE
    return any(
        (a < b if is_credit else a > b) and not agree(a, b)
        for a, b in zip(ours, theirs, strict=True)
    )


def can_use_bill(invoice: SheetInvoice) -> bool:
    """Every row is filled, and no amount claims more than 2B. IGST can't become CGST and SGST."""
    for row in invoice.rows:
        if row.value is None or not tax_of(row) or any(name in row.unreadable for name in AMOUNTS):
            return False
    return not claims_more(invoice.two_b, _in_1a(invoice), _in_2b(invoice.two_b))


def confirm_bill(invoice: SheetInvoice) -> None:
    invoice.bill_confirmed = _as_confirmed(invoice)


def uses_bill(invoice: SheetInvoice) -> bool:
    """The client confirmed it, and neither 1A nor 2B has changed since."""
    return invoice.bill_confirmed == _as_confirmed(invoice) and can_use_bill(invoice)


def _as_confirmed(invoice: SheetInvoice) -> list[str]:
    return [str(to_paisa(each)) for each in (*_in_1a(invoice), *_in_2b(invoice.two_b))]


def _in_1a(invoice: SheetInvoice) -> list[Decimal]:
    return [add_up(*(getattr(row, name) for row in invoice.rows)) for name in ("value", *TAXES)]


def _in_2b(two_b: TwoBInvoice) -> list[Decimal]:
    return [*two_b.amounts.each, two_b.cess or ZERO]
