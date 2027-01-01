"""What the shared review needs to know of one side: its tables, its columns and its checks."""

from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, field

from sqlalchemy import ColumnElement, cast, false, func
from sqlalchemy.dialects.postgresql import JSONPATH
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.core.side_name import SideName
from app.storage.tables import Base, Claim

NO_ROW = false()


@dataclass(frozen=True)
class Tables:
    """The two tables of a sheet, and what an invoice and a row are while being worked on.

    The fields have the same names in both, so they're copied as they are.
    """

    invoices: type[Base]
    rows: type[Base]
    invoice: type
    row: type
    attach: Callable[
        [Session, Claim, Collection], None
    ]  # the document each invoice was filled from


@dataclass(frozen=True)
class Side:
    name: SideName
    tables: Tables
    columns: Mapping[str, str]  # in the order of 1A, with the names the client sees
    details: Collection[str]  # the same on every row of an invoice
    # Gives the invoices it checked, as some can depend on those given
    recheck: Callable[..., set[int]]
    # Other invoices whose errors depend on these
    clashing: Callable[[Session, Claim, Collection[int]], set[int]]
    saved_in: Mapping[str, type[Base]]  # the client's lists an answer can be saved in
    searched: tuple[InstrumentedAttribute, ...]
    left_out: ColumnElement[bool]
    # Invoices to check again, as these answers were added or taken back
    with_answers: Callable[[Session, Claim, Collection[Base]], set[int]] = lambda *_: set()
    alone: ColumnElement[bool] = NO_ROW  # its rows are left out one by one
    has_suggestions: bool = False
    # An error is on one column, but some can't be corrected without seeing others
    with_field: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    with_name: Mapping[str, tuple[str, ...]] = field(default_factory=dict)

    @property
    def suggested(self) -> ColumnElement[bool]:
        """Rows with an HSN to accept or to pick."""
        path = '$[*] ? (@.field == "hsn" && exists(@.options[0]))'
        return func.jsonb_path_exists(self.tables.rows.errors, cast(path, JSONPATH))
