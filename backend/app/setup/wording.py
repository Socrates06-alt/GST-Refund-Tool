"""Errors that come on more than one screen, so they always read the same."""

from app.core.category import category_fits, read_category
from app.core.finding import Finding
from app.core.gstin import check_gstin
from app.core.hsn import check_hsn, is_service
from app.core.problems import Problem

BLOCKED_OR_NOT = (
    "Pick Yes if this ITC can't be claimed, No if it can, or Partially if only some of it can"
)
PICK_GOODS = "Pick Inputs, or Capital Goods if it's a machine or other asset"
PICK_SERVICE = "Pick Input Services, as an HSN that starts with 99 is a service"


def gstin_finding(gstin: str, client_gstin: str) -> Finding | None:
    problem = check_gstin(gstin)
    if problem is Problem.MISSING:
        return Finding("GSTIN missing", "Type the supplier's GSTIN", "gstin")
    if problem:
        return Finding("GSTIN invalid", "Correct it from the bill", "gstin")
    if gstin == client_gstin:
        return Finding("Client's own GSTIN", "Type the supplier's GSTIN instead", "gstin")
    return None


def hsn_finding(hsn: str) -> Finding | None:
    problem = check_hsn(hsn)
    if not problem:
        return None
    name = "HSN missing" if problem is Problem.MISSING else "HSN invalid"
    return Finding(name, "Type 4, 6 or 8 digits", "hsn")


def category_finding(category: str, hsn: str) -> Finding | None:
    """Only for an HSN that's right, as the category depends on it."""
    service, known = is_service(hsn), read_category(category)
    line = PICK_SERVICE if service else PICK_GOODS
    if known is None:
        return Finding("Category missing", line, "category")
    if not category_fits(known, hsn):
        means = "starts with 99, so it's a service" if service else "is for goods, not a service"
        why = f"The category here is {known}, but this HSN {means}."
        line = "Pick Input Services" if service else PICK_GOODS
        return Finding("Wrong category", line, "category", why)
    return None
