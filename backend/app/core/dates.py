"""Dates, months and financial years. The day always comes first."""

import re
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from app.core.problems import Unreadable
from app.core.text import clean_text

GST_START = date(2017, 7, 1)

MONTH_NAMES = (
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
)  # fmt: skip

_DATE = re.compile(r"([0-9]{1,2})[-/. ]([0-9]{1,2}|[A-Za-z]{3,9})[-/. ]([0-9]{4}|[0-9]{2})")
_MONTH = re.compile(r"(0[1-9]|1[0-2])-?([0-9]{4})")
_YEAR = re.compile(r"([0-9]{4})-([0-9]{2})")


def _now() -> datetime:
    return datetime.now(ZoneInfo("Asia/Kolkata"))


def today_in_india() -> date:
    return _now().date()


def month_number(name: str) -> int:
    """3 for "March" or "Mar"."""
    wanted = clean_text(name).lower()
    for number, month in enumerate(MONTH_NAMES, start=1):
        if wanted and wanted in (month.lower(), month[:3].lower()):
            return number
    raise Unreadable(name)


def read_date(value: object) -> date | None:
    """Reads 03/03/2025, 3-Mar-25 and Excel's own dates. Blank gives None."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = clean_text(value)
    if not text:
        return None
    match = _DATE.fullmatch(text)
    if not match:
        raise Unreadable(value)
    day, month, year = match.groups()
    month = int(month) if month.isdigit() else month_number(month)
    year = int(year) if len(year) == 4 else 2000 + int(year)
    try:
        return date(year, month, int(day))
    except ValueError:
        raise Unreadable(value) from None


def write_date(value: date) -> str:
    return value.strftime("%d-%m-%Y")


def financial_year(value: date) -> str:
    """April to March, such as "2024-25"."""
    start = value.year if value.month >= 4 else value.year - 1
    return f"{start}-{(start + 1) % 100:02d}"


@dataclass(frozen=True, order=True)
class Month:
    year: int
    month: int

    def __post_init__(self) -> None:
        if not 1 <= self.month <= 12:
            raise Unreadable(self.month)

    @classmethod
    def of(cls, value: date) -> "Month":
        return cls(value.year, value.month)

    @classmethod
    def read(cls, value: object) -> "Month":
        """Reads 032025 and 03-2025."""
        match = _MONTH.fullmatch(clean_text(value))
        if not match:
            raise Unreadable(value)
        return cls(int(match[2]), int(match[1]))

    @classmethod
    def from_2b(cls, tax_period: object, year: object) -> "Month":
        """From 2B's "Read me" sheet: Tax Period "March" and Financial Year "2024-25"."""
        years = _YEAR.fullmatch(clean_text(year))
        if not years or (int(years[1]) + 1) % 100 != int(years[2]):
            raise Unreadable(year)
        number = month_number(clean_text(tax_period))
        return cls(int(years[1]) + (number < 4), number)

    @property
    def next(self) -> "Month":
        return Month(self.year + self.month // 12, self.month % 12 + 1)

    @property
    def first_day(self) -> date:
        return date(self.year, self.month, 1)

    @property
    def last_day(self) -> date:
        return date.fromordinal(self.next.first_day.toordinal() - 1)

    @property
    def as_claim(self) -> str:
        """For the claim's From and To months: 032025."""
        return f"{self.month:02d}{self.year}"

    @property
    def as_period(self) -> str:
        """For GSTR-2B Return Period: 03-2025."""
        return f"{self.month:02d}-{self.year}"

    def __str__(self) -> str:
        return f"{MONTH_NAMES[self.month - 1]} {self.year}"


def months_between(first: Month, last: Month) -> list[Month]:
    """Every month from first to last. Empty if last comes before first."""
    months = []
    while first <= last:
        months.append(first)
        first = first.next
    return months


def write_months(first: Month, last: Month) -> str:
    """Such as "February 2025", or "January 2025 to March 2025"."""
    return str(first) if first == last else f"{first} to {last}"
