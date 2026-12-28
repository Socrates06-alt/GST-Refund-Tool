"""Step 7, 17(5) and eligibility, for each row once its HSN is known."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal

from app.core.document_type import DocumentType
from app.core.money import ZERO
from app.core.source import Source
from app.inward.from_2b import TwoBInvoice
from app.lists.blocked_credit import BlockedAnswer, items_to_ask

ELIGIBLE = {BlockedAnswer.NO: "Yes", BlockedAnswer.YES: "No", BlockedAnswer.PARTIALLY: "Partially"}


@dataclass(frozen=True)
class Eligibility:
    blocked: str = ""
    eligible: str = ""
    eligible_itc: Decimal | None = None
    sources: dict[str, Source] = field(default_factory=dict)


def answer_for(
    hsn: str, invoice: TwoBInvoice, saved: Mapping[str, BlockedAnswer]
) -> tuple[BlockedAnswer | None, Source | None]:
    """The 17(5) answer. None means it's to be asked, or the HSN isn't known yet."""
    if not hsn:
        return None, None
    if hsn in saved:
        return saved[hsn], Source.SAVED_ANSWER
    if items_to_ask(hsn, invoice.rate_date):
        return None, None
    return BlockedAnswer.NO, Source.RULE


def fill_eligibility(
    invoice: TwoBInvoice,
    total_tax: Decimal,
    answer: BlockedAnswer | None,
    answer_from: Source | None,
    *,
    only_row: bool,
) -> Eligibility:
    blocked = answer or ""
    sources = {"blocked": answer_from} if answer_from else {}
    available = invoice.document.itc_available
    if available is False:  # whatever the 17(5) answer
        sources |= {"eligible": Source.TWO_B, "eligible_itc": Source.TWO_B}
        return Eligibility(blocked, "No", ZERO, sources)
    if available is None or answer is None:
        return Eligibility(blocked, sources=sources)

    if answer is BlockedAnswer.NO and _smaller_reduction(invoice):
        sources |= {"eligible": Source.TWO_B}
        declared = invoice.document.declared_reduction
        if not only_row:
            # 2B gives one amount for the whole note, so the client types each row's share
            return Eligibility(blocked, "Partially", None, sources)
        return Eligibility(blocked, "Partially", declared, sources | {"eligible_itc": Source.TWO_B})
    if answer is BlockedAnswer.NO and _reduction_unclear(invoice):
        return Eligibility(blocked, sources=sources)

    sources |= {"eligible": Source.CALCULATED}
    if answer is BlockedAnswer.PARTIALLY:
        return Eligibility(blocked, ELIGIBLE[answer], None, sources)
    amount = total_tax if answer is BlockedAnswer.NO else ZERO
    sources |= {"eligible_itc": Source.CALCULATED}
    return Eligibility(blocked, ELIGIBLE[answer], amount, sources)


def _is_credit(invoice: TwoBInvoice) -> bool:
    return invoice.document.type is DocumentType.CREDIT_NOTE


def _reduction_unclear(invoice: TwoBInvoice) -> bool:
    """2B says No under "Whether ITC to be reduced". What to do then isn't decided yet."""
    return _is_credit(invoice) and invoice.document.itc_to_be_reduced is False


def _smaller_reduction(invoice: TwoBInvoice) -> bool:
    """The client declared less ITC to be reduced than the note's full tax."""
    declared = invoice.document.declared_reduction
    if not _is_credit(invoice) or declared is None or _reduction_unclear(invoice):
        return False
    return declared < invoice.amounts.tax + (invoice.cess or ZERO)
