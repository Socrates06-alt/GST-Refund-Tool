"""The master in the client box. Uploaded and typed rows go through the same rules."""

from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import asdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.category import Category, category_fits, read_category
from app.core.finding import Finding
from app.core.gstin import check_gstin
from app.core.hsn import is_service
from app.core.problems import Problem
from app.readers.master import MasterRow, read_master
from app.readers.table import UnreadCell
from app.setup.wording import hsn_finding
from app.storage.records import check_version, get_own
from app.storage.tables import Client, MasterEntry


def remove_repeats(rows: Iterable[MasterRow]) -> list[MasterRow]:
    """Keeps a row once if it's repeated exactly. The first one stays in its place."""
    return list(dict.fromkeys(rows))


def check_master(rows: Sequence[MasterRow | MasterEntry], client_gstin: str) -> list[list[Finding]]:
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


def _check_gstin(row: MasterRow | MasterEntry, client_gstin: str) -> list[Finding]:
    problem = check_gstin(row.gstin)
    if problem is Problem.MISSING:
        return [Finding("GSTIN missing", "Type the supplier's GSTIN", "gstin")]
    if problem:
        return [Finding("GSTIN invalid", "Check it with the bill", "gstin")]
    if row.gstin == client_gstin:
        return [Finding("Client's own GSTIN", "Type the supplier's GSTIN instead", "gstin")]
    return []


def _check_hsn(row: MasterRow | MasterEntry) -> list[Finding]:
    finding = hsn_finding(row.hsn)
    return [finding] if finding else []


def _check_category(row: MasterRow | MasterEntry) -> list[Finding]:
    service = is_service(row.hsn)
    category: Category | None = read_category(row.category)
    if category is None:
        line = "Pick Input Services" if service else "Pick Inputs or Capital Goods"
        return [Finding("Category missing", line, "category")]
    if not category_fits(category, row.hsn):
        line = "SAC 99 is always Input Services" if service else "Goods can't be Input Services"
        return [Finding("Wrong category", line, "category")]
    return []


def list_master(session: Session, client: Client) -> list[tuple[MasterEntry, list[Finding]]]:
    """Every row with what's wrong in it. Rows with an error aren't used until corrected."""
    entries = _entries(session, client)
    return list(zip(entries, check_master(entries, client.gstin), strict=True))


def usable_master(session: Session, client: Client) -> list[MasterEntry]:
    """The rows without an error."""
    return [entry for entry, found in list_master(session, client) if not found]


def upload_master(session: Session, client: Client, content: bytes) -> tuple[UnreadCell, ...]:
    """Adds the file's rows to the master. Rows already there stay as they are.

    Gives the cells that couldn't be read. A file that can't be used raises a FileError.
    """
    file = read_master(content)
    present = {_as_row(entry) for entry in _entries(session, client)}
    new = [row for row in remove_repeats(file.rows) if row not in present]
    session.add_all(MasterEntry(client_id=client.id, **asdict(row)) for row in new)
    return file.unread


def add_to_master(session: Session, client: Client, row: MasterRow) -> MasterEntry:
    """Adds one row. If it's already there, that one is given back."""
    if existing := _same_as(session, client, row):
        return existing
    entry = MasterEntry(client_id=client.id, **asdict(row))
    session.add(entry)
    session.flush()
    return entry


def change_master(
    session: Session, client: Client, entry_id: int, seen: int, row: MasterRow
) -> MasterEntry:
    """Changes one row. If that makes it a repeat of another, only one of them is kept."""
    entry = get_own(session, MasterEntry, client.id, entry_id)
    check_version(entry, seen)
    twin = _same_as(session, client, row)
    if twin and twin is not entry:
        session.delete(twin)
    for field, value in asdict(row).items():
        setattr(entry, field, value)
    session.flush()
    return entry


def remove_from_master(session: Session, client: Client, entry_id: int, seen: int) -> None:
    entry = get_own(session, MasterEntry, client.id, entry_id)
    check_version(entry, seen)
    session.delete(entry)
    session.flush()


def _entries(session: Session, client: Client) -> list[MasterEntry]:
    query = select(MasterEntry).where(MasterEntry.client_id == client.id).order_by(MasterEntry.id)
    return list(session.scalars(query))


def _same_as(session: Session, client: Client, row: MasterRow) -> MasterEntry | None:
    query = select(MasterEntry).filter_by(client_id=client.id, **asdict(row)).limit(1)
    return session.scalar(query)


def _as_row(entry: MasterEntry) -> MasterRow:
    return MasterRow(entry.gstin, entry.name, entry.hsn, entry.category)
