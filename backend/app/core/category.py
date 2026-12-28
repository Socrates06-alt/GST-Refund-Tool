"""Category of Inward Supplies, and whether it fits the HSN."""

from enum import StrEnum

from app.core.hsn import is_service
from app.core.text import clean_text


class Category(StrEnum):
    INPUTS = "Inputs"
    INPUT_SERVICES = "Input Services"
    CAPITAL_GOODS = "Capital Goods"


def read_category(value: object) -> Category | None:
    """The category in its standard spelling, or None if it's blank or something else."""
    text = clean_text(value).lower()
    return next((category for category in Category if category.lower() == text), None)


def category_fits(category: Category, hsn: str) -> bool:
    return is_service(hsn) == (category is Category.INPUT_SERVICES)
