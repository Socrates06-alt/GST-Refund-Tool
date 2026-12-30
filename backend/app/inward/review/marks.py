"""What the review shows on a row: errors, which stop the export, and notes, which don't."""

from dataclasses import dataclass, field
from enum import StrEnum

from app.core.finding import Finding


class Choice(StrEnum):
    """What the client can pick below an error or a note."""

    USE_2B = "Use 2B's amounts"
    YES_USE_2B = "Yes, use 2B's amounts"
    KEEP_HSN = "Keep this HSN"
    ADD_ROW = "Add row"
    REMOVE_ROW = "Remove this row"
    REMOVE_MATCH = "Remove the match"
    PUT_BACK_DETAILS = "Put 2B's details back"
    LEAVE_OUT = "Leave out invoice"
    BRING_BACK = "Bring back invoice"


ROW = "{row}"  # in the wording: the Sr. No. of the other row, known only when it's shown


@dataclass(frozen=True)
class Option:
    """A value the client can pick for the cell, and its category in the master."""

    value: str
    category: str


@dataclass(frozen=True)
class Mark(Finding):
    choices: tuple[Choice, ...] = ()
    options: tuple[Option, ...] = ()
    pick: Choice | None = None  # what picking an option does. Otherwise it's put in the cell
    other_row: int | None = None
    group: str = ""  # its name in the status filter, if its own name has a figure in it


@dataclass
class RowMarks:
    errors: list[Mark] = field(default_factory=list)
    notes: list[Mark] = field(default_factory=list)
