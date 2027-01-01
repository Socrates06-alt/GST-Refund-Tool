"""Keeps what the checks found on each row."""

from collections.abc import Collection, Iterable
from dataclasses import asdict

from sqlalchemy import bindparam, select, update
from sqlalchemy.orm import Session

from app.review.marks import Mark, RowMarks
from app.storage.tables import Base, Claim


def save_found(session: Session, rows: type[Base], marks: Iterable[tuple[int, RowMarks]]) -> None:
    """Only the rows where something changed. The version of a row stays the same."""
    found = {
        row_id: {
            "errors": [to_saved(mark) for mark in each.errors],
            "notes": [to_saved(mark) for mark in each.notes],
        }
        for row_id, each in marks
    }
    table = rows.__table__
    query = select(table.c.id, table.c.errors, table.c.notes).where(table.c.id.in_(found))
    changed = [
        {"row": row.id, **found[row.id]}
        for row in session.execute(query)
        if (row.errors, row.notes) != (found[row.id]["errors"], found[row.id]["notes"])
    ]
    if changed:
        statement = update(table).where(table.c.id == bindparam("row"))
        session.connection().execute(
            statement.values(errors=bindparam("errors"), notes=bindparam("notes")), changed
        )


def to_saved(mark: Mark) -> dict:
    """Only what's filled, as most marks need just a name, a line and a cell."""
    return {
        name: list(value) if isinstance(value, tuple) else value
        for name, value in asdict(mark).items()
        if value
    }


def claim_names(session: Session, ids: Collection[int]) -> dict[int, str]:
    """The months of other claims, to say where the same number is."""
    claims = session.scalars(select(Claim).where(Claim.id.in_(ids))) if ids else ()
    return {claim.id: claim.title for claim in claims}
