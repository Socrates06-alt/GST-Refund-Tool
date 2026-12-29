"""Step 7, 17(5) and eligibility, for each row once its HSN is known."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal

from app.core.document_type import DocumentType
from app.core.money import ZERO
from app.core.source import Source
from app.inward.from_2b import TwoBInvoice
from app.lists.blocked_credit import BlockedAnswer, items_to_ask

YES, NO, PARTIALLY = "Yes", "No", "Partially"
ELIGIBLE = {BlockedAnswer.NO: YES, BlockedAnswer.YES: NO, BlockedAnswer.PARTIALLY: PARTIALLY}

BLOCKED = {
    BlockedAnswer.NO: "this ITC isn't blocked",
    BlockedAnswer.YES: "this ITC is blocked",
    BlockedAnswer.PARTIALLY: "only some of this ITC is blocked",
}


@dataclass(frozen=True)
class Eligibility:
    blocked: str = ""
    eligible: str = ""
    eligible_itc: Decimal | None = None
    sources: dict[str, Source] = field(default_factory=dict)


@dataclass(frozen=True)
class Expected:
    """What Eligible for ITC must be. If there's more than one, the client picks."""

    answers: tuple[str, ...]
    reason: str = ""
    source: Source = Source.CALCULATED


def answer_for(
    hsn: str, on: date, saved: Mapping[str, BlockedAnswer]
) -> tuple[BlockedAnswer | None, Source | None]:
    """The 17(5) answer. None means it's to be asked, or the HSN isn't known yet."""
    if not hsn:
        return None, None
    if hsn in saved:
        return saved[hsn], Source.SAVED_ANSWER
    if items_to_ask(hsn, on):
        return None, None
    return BlockedAnswer.NO, Source.RULE


def expected_eligible(invoice: TwoBInvoice, answer: BlockedAnswer | None) -> Expected:
    available = invoice.document.itc_available
    if available is False:  # whatever the 17(5) answer
        return Expected((NO,), "2B says ITC isn't available", Source.TWO_B)
    if answer is None:
        return Expected(())
    usual, reason = ELIGIBLE[answer], f"17(5) is {answer}, so {BLOCKED[answer]}"
    if available is None:
        return Expected(tuple(dict.fromkeys((usual, NO))), reason)
    if answer is BlockedAnswer.NO and _not_to_be_reduced(invoice):
        return Expected((NO,), "2B says this note doesn't reduce the ITC", Source.TWO_B)
    if answer is BlockedAnswer.NO and _smaller_reduction(invoice):
        return Expected(
            (PARTIALLY,), "2B says only some of this note's tax reduces the ITC", Source.TWO_B
        )
    return Expected((usual,), reason)


def eligible_amount(
    invoice: TwoBInvoice,
    answer: BlockedAnswer | None,
    eligible: str,
    total_tax: Decimal,
    *,
    only_row: bool,
) -> tuple[Decimal | None, Source | None]:
    """None means the client types it."""
    if eligible == YES:
        return total_tax, Source.CALCULATED
    if eligible == NO:
        return ZERO, expected_eligible(invoice, answer).source
    # 2B gives one amount for the whole note, so for split rows the client types each share
    declared = answer is BlockedAnswer.NO and _smaller_reduction(invoice)
    if eligible == PARTIALLY and declared and only_row:
        return invoice.document.declared_reduction, Source.TWO_B
    return None, None


def fill_eligibility(
    invoice: TwoBInvoice,
    total_tax: Decimal,
    answer: BlockedAnswer | None,
    answer_from: Source | None,
    *,
    only_row: bool,
) -> Eligibility:
    expected = expected_eligible(invoice, answer)
    unclear = invoice.document.itc_available is None
    eligible = expected.answers[0] if expected.answers and not unclear else ""
    amount, amount_from = eligible_amount(invoice, answer, eligible, total_tax, only_row=only_row)
    sources = {
        "blocked": answer_from,
        "eligible": expected.source if eligible else None,
        "eligible_itc": amount_from,
    }
    sources = {name: source for name, source in sources.items() if source}
    return Eligibility(answer or "", eligible, amount, sources)


def _is_credit(invoice: TwoBInvoice) -> bool:
    return invoice.type is DocumentType.CREDIT_NOTE


def _not_to_be_reduced(invoice: TwoBInvoice) -> bool:
    """The client told the portal No under "Whether ITC to be reduced"."""
    return _is_credit(invoice) and invoice.document.itc_to_be_reduced is False


def _smaller_reduction(invoice: TwoBInvoice) -> bool:
    """The client declared less ITC to be reduced than the note's full tax."""
    declared = invoice.document.declared_reduction
    if not _is_credit(invoice) or declared is None or _not_to_be_reduced(invoice):
        return False
    return declared < invoice.amounts.tax + (invoice.cess or ZERO)


def smaller_reduction(invoice: TwoBInvoice) -> Decimal | None:
    """How much ITC 2B says a credit note reduces, if that's less than its full tax."""
    if _not_to_be_reduced(invoice):
        return ZERO
    return invoice.document.declared_reduction if _smaller_reduction(invoice) else None
