"""Rules for the master, for uploaded and typed rows alike. See setup_rules.md, Master."""

from collections import defaultdict
from collections.abc import Iterable, Sequence

from app.core.category import Category, category_fits, read_category
from app.core.finding import Finding
from app.core.gstin import check_gstin
from app.core.hsn import check_hsn, is_service
from app.core.problems import Problem
from app.readers.master import MasterRow


def remove_repeats(rows: Iterable[MasterRow]) -> list[MasterRow]:
    """Keeps a row once if it's repeated exactly. The first one stays in its place."""
    return list(dict.fromkeys(rows))


def check_master(rows: Sequence[MasterRow], client_gstin: str) -> list[list[Finding]]:
    """What's wrong with each row, in the same order. A row with nothing wrong can be used."""
    categories = defaultdict(set)
    for row in rows:
        if category := read_category(row.category):
            categories[row.gstin, row.hsn].add(category)

    findings = []
    for row in rows:
        # The category depends on the HSN, so it's checked only once the HSN is right
        found = [*_check_gstin(row, client_gstin), *(_check_hsn(row) or _check_category(row))]
        if not found and len(categories[row.gstin, row.hsn]) > 1:
            line = "This supplier and HSN is listed twice"
            found = [Finding("Two categories", line, "category")]
        findings.append(found)
    return findings


def _check_gstin(row: MasterRow, client_gstin: str) -> list[Finding]:
    problem = check_gstin(row.gstin)
    if problem is Problem.MISSING:
        return [Finding("GSTIN missing", "Type the supplier's GSTIN", "gstin")]
    if problem:
        return [Finding("GSTIN invalid", "Check it with the bill", "gstin")]
    if row.gstin == client_gstin:
        return [Finding("Client's own GSTIN", "Type the supplier's GSTIN instead", "gstin")]
    return []


def _check_hsn(row: MasterRow) -> list[Finding]:
    problem = check_hsn(row.hsn)
    if not problem:
        return []
    name = "HSN missing" if problem is Problem.MISSING else "HSN invalid"
    return [Finding(name, "Type 4, 6 or 8 digits", "hsn")]


def _check_category(row: MasterRow) -> list[Finding]:
    service = is_service(row.hsn)
    category: Category | None = read_category(row.category)
    if category is None:
        line = "Pick Input Services" if service else "Pick Inputs or Capital Goods"
        return [Finding("Category missing", line, "category")]
    if not category_fits(category, row.hsn):
        line = "SAC 99 is always Input Services" if service else "Goods can't be Input Services"
        return [Finding("Wrong category", line, "category")]
    return []
