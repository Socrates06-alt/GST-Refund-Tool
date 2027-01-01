"""What the shared review needs to know of one side: its tables, its columns and its checks."""

from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, field

from sqlalchemy import ColumnElement
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.core.side_name import SideName
from app.storage.tables import Base, Claim, Client


@dataclass(frozen=True)
class Tables:
    """The two tables of a sheet, and what an invoice and a row are while being worked on.

    The fields have the same names in both, so they're copied as they are.
    """

    invoices: type[Base]
    rows: type[Base]
    invoice: type
    row: type
    attach: Callable[[Session, Collection], None]  # the document each invoice was filled from


@dataclass(frozen=True)
class Side:
    name: SideName
    tables: Tables
    columns: Mapping[str, str]  # in the order of 1A, with the names the client sees
    details: Collection[str]  # the same on every row of an invoice
    recheck: Callable[[Session, Client, Claim, Collection[int] | None], None]
    # Other invoices whose errors depend on these
    clashing: Callable[[Session, Claim, Collection[int]], set[int]]
    saved_in: Mapping[str, type[Base]]  # the client's lists an answer can be saved in
    # Invoices to check again, as these answers were added or taken back
    with_answers: Callable[[Session, Claim, Collection[Base]], set[int]]
    searched: tuple[InstrumentedAttribute, ...]
    left_out: ColumnElement[bool]
    # An error is on one column, but some can't be corrected without seeing others
    with_field: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    with_name: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
