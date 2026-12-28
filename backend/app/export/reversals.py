"""The reversal amounts of 3B that the utility needs at the top of the JSON.

They'll come from the 3B screen later. Until then they're given with the request.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal

from app.core.finding import Finding, refuse_if
from app.core.money import MAX_DIGITS, ZERO, read_amount
from app.core.problems import Unreadable

SETS = ("rvslCGST", "rvslOthr")
HEADS = ("tolIGST", "tolCGST", "tolSGST", "tolCess")
FIELDS = tuple(f"{group}.{head}" for group in SETS for head in HEADS)


@dataclass(frozen=True)
class Reversals:
    amounts: Mapping[str, Decimal]  # by field

    def as_text(self) -> dict[str, str]:
        """As it was typed, to be read again later."""
        return {field: str(amount) for field, amount in self.amounts.items()}

    def as_json(self) -> dict:
        return {
            group: {head: f"{self.amounts[f'{group}.{head}']:.2f}" for head in HEADS}
            for group in SETS
        }


NO_REVERSALS = Reversals(dict.fromkeys(FIELDS, ZERO))


def read_reversals(typed: Mapping[str, object]) -> Reversals:
    """All eight are needed. If there was no reversal, it's 0, never blank."""
    amounts, findings = {}, []
    for field in FIELDS:
        try:
            amount = read_amount(typed.get(field))
        except Unreadable:
            findings.append(Finding("Reversal invalid", "Type an amount, such as 1500.00", field))
            continue
        if amount is None:
            line = "Type them as in GSTR-3B, or 0 if there are none"
            findings.append(Finding("Reversals missing", line, field))
        elif abs(amount) >= Decimal(10) ** MAX_DIGITS:
            findings.append(Finding("Reversal invalid", f"Use up to {MAX_DIGITS} digits", field))
        else:
            amounts[field] = amount
    refuse_if(findings)
    return Reversals(amounts)
