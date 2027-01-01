"""Reads a filed GSTR-3B, which the portal gives only as a PDF.

Its text is put on one line, as a long name or amount can go over several. Each row is then
found by its name. If any is missing, the file isn't used, so an amount is never guessed.
"""

import re
from collections.abc import Mapping
from dataclasses import dataclass
from io import BytesIO

from pypdf import PdfReader

from app.core.dates import MONTH_NAMES, Month
from app.core.gstin import check_gstin, clean_gstin
from app.core.money import read_amount
from app.readers.errors import (
    cannot_read_gstr_3b,
    gstr_3b_not_filed,
    not_a_gstr_3b,
    not_a_monthly_3b,
)

MOST_PAGES = 10  # a 3B has 3
TAXES = ("igst", "cgst", "sgst", "cess")

SALES = "3.1(a)"
REVERSE_CHARGE = "3.1(d)"
REVERSE_CHARGE_ITC = "4(A)(3)"
OTHER_ITC = "4(A)(5)"
REVERSED_BY_RULES = "4(B)(1)"
REVERSED_OTHERS = "4(B)(2)"

_AMOUNT = r"(-|-?[0-9][0-9,]*\.[0-9]{2})"
_FOUR = rf"{_AMOUNT} {_AMOUNT} {_AMOUNT} {_AMOUNT}(?= |$)"
_FIVE = rf"{_AMOUNT} {_FOUR}"
# In the order of the form. Each is looked for after the one before it
_ROWS = {
    SALES: rf"\(a\) Outward taxable supplies \(other than zero rated.*?exempted\) {_FIVE}",
    REVERSE_CHARGE: rf"\(d\) Inward supplies \(liable to reverse charge\) {_FIVE}",
    REVERSE_CHARGE_ITC: (
        r"ITC Available \(whether in full or part\).*?"
        rf"\(3\) Inward supplies liable to reverse charge \(other than 1 & 2 above\) {_FOUR}"
    ),
    OTHER_ITC: rf"\(5\) All other ITC {_FOUR}",
    REVERSED_BY_RULES: rf"ITC Reversed \(1\) As per rules? [^()]*?(?:\(5\) )?{_FOUR}",
    REVERSED_OTHERS: rf"\(2\) Others {_FOUR}",
}
_GSTIN = re.compile(r"GSTIN of the supplier ([0-9A-Z]{15})\b")
_ARN = re.compile(r"\bARN ([A-Z]{2}[0-9]{6}[0-9A-Z]{7})\b")
_PERIOD = re.compile(r"\bYear ([0-9]{4})-[0-9]{2} Period ([A-Za-z]+)(?= (?:GSTIN|1\.))")


@dataclass(frozen=True)
class Gstr3b:
    month: Month
    gstin: str
    rows: Mapping[str, Mapping[str, str]]  # each amount as text, such as "1500.00"


def is_pdf(content: bytes) -> bool:
    return b"%PDF-" in content[:1024]


def read_gstr_3b(content: bytes) -> Gstr3b:
    text = _text_of(content)
    if "Form GSTR-3B" not in text:
        raise not_a_gstr_3b() if text else cannot_read_gstr_3b()  # a scan has no text
    gstin = _GSTIN.search(text)
    if gstin is None or check_gstin(clean_gstin(gstin[1])):
        raise cannot_read_gstr_3b()
    if not _ARN.search(text):
        raise gstr_3b_not_filed()
    return Gstr3b(_month_of(text), gstin[1], _rows_of(text))


def _text_of(content: bytes) -> str:
    """On one line, and without the word FILED that's printed across each page."""
    try:
        pages = PdfReader(BytesIO(content)).pages[:MOST_PAGES]
        text = "\n".join(page.extract_text() for page in pages)
    except Exception as error:  # a damaged or locked file can fail in almost any way
        raise cannot_read_gstr_3b() from error
    return " ".join(re.sub(r"(?m)^\s*FILED\s*$", "", text).split())


def _month_of(text: str) -> Month:
    period = _PERIOD.search(text)
    if period is None or period[2] not in MONTH_NAMES:  # a quarter is such as Jan-Mar
        raise not_a_monthly_3b()
    month = MONTH_NAMES.index(period[2]) + 1
    return Month(int(period[1]) + (month < 4), month)


def _rows_of(text: str) -> dict[str, dict[str, str]]:
    rows, at = {}, 0
    for name, pattern in _ROWS.items():
        found = re.compile(pattern).search(text, at)
        if found is None:
            raise cannot_read_gstr_3b()
        at = found.end()
        amounts = ["0.00" if one == "-" else str(read_amount(one)) for one in found.groups()]
        names = TAXES if len(amounts) == len(TAXES) else ("value", *TAXES)
        rows[name] = dict(zip(names, amounts, strict=True))
    return rows
