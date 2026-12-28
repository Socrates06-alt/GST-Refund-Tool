"""Cleaning text that comes from Excel cells."""

import re
import unicodedata

MAX_NAME = 100

# Excel writes some hidden characters as _x0004_
_EXCEL_HIDDEN = re.compile(r"_x[0-9A-Fa-f]{4}_")
_SPACES = re.compile(r"\s+")


def clean_text(value: object) -> str:
    """A cell as text, without hidden characters or extra spaces. Blank gives ""."""
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        value = int(value)  # Excel may hold 640610 as 640610.0
    text = _EXCEL_HIDDEN.sub("", str(value))
    text = "".join(c for c in text if c.isspace() or unicodedata.category(c) not in ("Cc", "Cf"))
    return _SPACES.sub(" ", text).strip()


def clean_name(value: object) -> str:
    """A supplier's name. The utility doesn't allow " or / in it."""
    return clean_text(clean_text(value).replace('"', "").replace("/", ""))
