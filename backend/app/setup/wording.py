"""Errors that come on more than one screen, so they always read the same."""

from app.core.finding import Finding
from app.core.hsn import check_hsn
from app.core.problems import Problem


def hsn_finding(hsn: str) -> Finding | None:
    problem = check_hsn(hsn)
    if not problem:
        return None
    name = "HSN missing" if problem is Problem.MISSING else "HSN invalid"
    return Finding(name, "Type 4, 6 or 8 digits", "hsn")
