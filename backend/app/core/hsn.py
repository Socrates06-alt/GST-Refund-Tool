"""HSN and SAC. Always kept as text, so a zero at the front isn't lost."""

import re

from app.core.problems import Problem
from app.core.text import clean_text

_FORMAT = re.compile(r"[0-9]{4}|[0-9]{6}|[0-9]{8}")


def clean_hsn(value: object) -> str:
    return clean_text(value).replace(" ", "")


def check_hsn(hsn: str) -> Problem | None:
    if not hsn:
        return Problem.MISSING
    return None if _FORMAT.fullmatch(hsn) else Problem.INVALID


def is_service(hsn: str) -> bool:
    return hsn.startswith("99")
