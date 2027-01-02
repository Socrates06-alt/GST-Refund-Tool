"""Checks a whole side of a claim, and only if something has changed since the last time."""

from collections.abc import Iterator
from datetime import date
from hashlib import sha256
from pathlib import Path

from sqlalchemy import ColumnElement, Text, cast, func, select
from sqlalchemy.dialects.postgresql import aggregate_order_by
from sqlalchemy.orm import Session

from app.core.dates import today_in_india
from app.review.side import Side
from app.storage.tables import Base, Claim, ClaimFile, ClaimMonth, Client, LastCheck

_APP = Path(__file__).parents[1]


def _digest(parts: list[str]) -> str:
    return sha256("\n".join(parts).encode()).hexdigest()


# The rules themselves, as a new release can check more. Read as the tool starts, since the files
# can be newer than what's running
_RULES = _digest([file.read_text("utf-8") for file in sorted(_APP.rglob("*.py"))])


def check_all(
    session: Session, side: Side, client: Client, claim: Claim, *, today: date | None = None
) -> None:
    """Checks every row, whether anything has changed or not. The claim must be held."""
    today = today or today_in_india()
    # Before checking, so what someone changes elsewhere meanwhile is checked the next time
    around = _around(session, side, client, claim, today)
    side.recheck(session, client, claim, None, today=today)
    made_on = _digest([around, _sheet(session, side, claim)])
    last = _last(session, side, claim)
    if last is None:
        session.add(LastCheck(claim_id=claim.id, side=side.name, made_on=made_on))
    else:
        last.made_on = made_on
    session.flush()


def check_if_changed(
    session: Session, side: Side, client: Client, claim: Claim, *, today: date | None = None
) -> None:
    """The errors are always as if every row was checked now."""
    today = today or today_in_india()
    last = _last(session, side, claim)
    if last is not None:
        now = [_around(session, side, client, claim, today), _sheet(session, side, claim)]
        if last.made_on == _digest(now):
            return
    check_all(session, side, client, claim, today=today)


def _last(session: Session, side: Side, claim: Claim) -> LastCheck | None:
    query = select(LastCheck).where(LastCheck.claim_id == claim.id, LastCheck.side == side.name)
    return session.scalar(query)


def _around(session: Session, side: Side, client: Client, claim: Claim, today: date) -> str:
    """Everything outside the sheet that an error can depend on.

    What was read from a file never changes, so its files are enough.
    """
    invoices = side.tables.invoices
    claims = select(Claim.id).where(Claim.client_id == client.id)
    tables = [
        (Client, Client.id == client.id),
        (Claim, Claim.client_id == client.id),
        (ClaimMonth, ClaimMonth.client_id == client.id),
        (ClaimFile, ClaimFile.claim_id.in_(claims)),
        *((each, each.client_id == client.id) for each in side.saved_in.values()),
        (invoices, invoices.claim_id.in_(claims) & (invoices.claim_id != claim.id)),
    ]
    return _digest([_RULES, today.isoformat(), *_contents(session, tables)])


def _sheet(session: Session, side: Side, claim: Claim) -> str:
    """The sheet with the errors on it, so they're also known to be as the last check left them."""
    invoices, rows = side.tables.invoices, side.tables.rows
    mine = select(invoices.id).where(invoices.claim_id == claim.id)
    tables = [(invoices, invoices.claim_id == claim.id), (rows, rows.invoice_id.in_(mine))]
    return _digest(list(_contents(session, tables)))


def _contents(
    session: Session, tables: list[tuple[type[Base], ColumnElement[bool]]]
) -> Iterator[str]:
    """A short text for each table, different if any cell of these rows is, or if one is gone."""
    for table, which in tables:
        row = func.md5(cast(table.__table__.table_valued(), Text))
        joined = func.string_agg(row, aggregate_order_by("", table.id))
        yield session.scalar(select(func.coalesce(func.md5(joined), "")).where(which))
