"""The value, rate and tax of a row depend on each other.

When the client changes one and they no longer agree, this says which other one to correct too.
Each side then works out its new amount. Nothing is changed until the client accepts it.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Protocol

from app.core.money import agree, tax_at
from app.review.check_amounts import HasTaxes, tax_of

HEADS = ("igst", "cgst", "sgst")


class Part(StrEnum):
    RATE = "rate"
    TAX = "tax"


@dataclass(frozen=True)
class Correction:
    row_id: int
    part: Part
    now: Decimal
    new: Decimal
    rate: Decimal  # the one the tax is worked out at, or the new one
    cells: Mapping[str, Decimal | None]  # what each cell gets


class Row(HasTaxes, Protocol):
    def is_typed(self, name: str) -> bool: ...


def part_to_correct(before: Row, row: Row, changed: str) -> Part | None:
    """None if they agree, or if the client typed the other one too, as the value may be wrong."""
    if changed not in ("value", "rate", *HEADS) or not disagree(row):
        return None
    tax_typed = any(row.is_typed(head) for head in HEADS)
    if changed in HEADS:
        part, was_right = Part.RATE, _head_was_right(before, changed)
    else:
        part, was_right = Part.TAX, _is_clear(before) and not disagree(before)
        if changed == "value" and not was_right and tax_typed:
            part = Part.RATE
    typed = tax_typed if part is Part.TAX else row.is_typed("rate")
    return part if was_right or not typed else None


def disagree(row: Row) -> bool:
    """The tax isn't value × rate, and each of them is filled and has no other error."""
    return _is_clear(row) and not agree(tax_at(row.value, row.rate), tax_of(row))


def _is_clear(row: Row) -> bool:
    if {*row.unreadable} & {"value", "rate", *HEADS} or row.value is None or row.rate is None:
        return False
    both_or_none = bool(row.cgst) == bool(row.sgst) and agree(row.cgst or 0, row.sgst or 0)
    return row.value > 0 and row.rate >= 0 and tax_of(row) > 0 and both_or_none


def _head_was_right(before: Row, head: str) -> bool:
    """CGST and SGST are typed one after the other, so each is checked by itself."""
    amount = getattr(before, head)
    if not amount or before.value is None or before.rate is None:
        return False
    return agree(tax_at(before.value, before.rate), amount * (1 if head == "igst" else 2))
