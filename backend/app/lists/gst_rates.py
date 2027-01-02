"""GST rates by date. The rules are in GST_list.md."""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from enum import StrEnum
from functools import cache

from app.core.hsn import is_service
from app.core.money import agree, tax_at
from app.lists.data_files import in_force, read_iso, read_rows

ANY = "any"
ANY_GOODS = "any goods"


class RateAnswer(StrEnum):
    MAIN = "main rate"
    SPECIAL = "special rate that fits the HSN"
    WRONG_HSN = "special rate that doesn't fit the HSN"
    HSN_NEEDED = "special rate, but the HSN is blank"
    NOT_LISTED = "not in the list for that date"


@dataclass(frozen=True)
class Rate:
    rate: Decimal
    start: date
    end: date | None
    supply: str
    codes: tuple[str, ...]

    @property
    def is_main(self) -> bool:
        return self.codes == (ANY,)

    def applies(self, on: date, is_note: bool) -> bool:
        """A credit or debit note may carry the old rate of its original invoice."""
        return in_force(self.start, None if is_note else self.end, on)

    def fits(self, hsn: str) -> bool:
        if self.is_main:
            return True
        if self.codes == (ANY_GOODS,):
            return not is_service(hsn)
        return hsn.startswith(self.codes)


@cache
def all_rates() -> tuple[Rate, ...]:
    return tuple(
        Rate(
            rate=Decimal(row["rate"]),
            start=date.fromisoformat(row["from"]),
            end=read_iso(row["to"]),
            supply=row["for"],
            codes=tuple(row["codes"].split("; ")),
        )
        for row in read_rows("gst_rates.csv")
    )


def judge_rate(rate: Decimal, on: date, hsn: str, *, is_note: bool = False) -> RateAnswer:
    """Whether a rate is normal for this date and HSN."""
    found = [r for r in all_rates() if r.rate == rate and r.applies(on, is_note)]
    if not found:
        return RateAnswer.NOT_LISTED
    if any(r.is_main for r in found):
        return RateAnswer.MAIN
    if not hsn:
        return RateAnswer.HSN_NEEDED
    return RateAnswer.SPECIAL if any(r.fits(hsn) for r in found) else RateAnswer.WRONG_HSN


def rates_on(on: date) -> tuple[Decimal, ...]:
    """Every rate there was on this date, the lowest first."""
    return tuple(sorted({r.rate for r in all_rates() if r.applies(on, is_note=False)}))


def rate_from_tax(
    value: Decimal, tax: Decimal, on: date, *, is_note: bool = False
) -> Decimal | None:
    """The listed rate that gives this tax within ₹1, or None.

    If more than one fits, as on small invoices, the nearest is used. If two are equally near,
    the main rate.
    """
    if value <= 0 or tax <= 0:
        return None
    fitting = [
        r for r in all_rates() if r.applies(on, is_note) and agree(tax_at(value, r.rate), tax)
    ]
    if not fitting:
        return None
    return min(
        fitting, key=lambda r: (abs(tax_at(value, r.rate) - tax), not r.is_main, r.rate)
    ).rate
