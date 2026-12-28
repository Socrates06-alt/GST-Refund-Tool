"""What the checks need to know besides the invoice itself."""

from dataclasses import dataclass
from datetime import date

from app.core.dates import Month
from app.inward.rows import Master


@dataclass(frozen=True)
class Context:
    client_gstin: str
    last_month: Month  # of the claim
    today: date
    master: Master
