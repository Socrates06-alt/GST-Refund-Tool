"""What the review shows on a row: errors, which stop the export, and notes, which don't."""

from dataclasses import dataclass, field
from enum import StrEnum

from app.core.finding import Finding


class Choice(StrEnum):
    """What the client can pick below an error or a note."""

    USE_2B = "Use 2B's amounts"
    YES_USE_2B = "Yes, use 2B's amounts"
    USE_BILL = "2B is wrong, use the bill's"
    KEEP_HSN = "Keep this HSN"
    SPLIT = "Split by rates"
    ADD_ROW = "Add row"
    REMOVE_ROW = "Remove this row"
    REMOVE_MATCH = "Remove the match"
    PUT_BACK_DETAILS = "Put 2B's details back"
    USE_GSTR1 = "Use GSTR-1's amounts"
    PUT_BACK_GSTR1 = "Put GSTR-1's details back"
    LEAVE_OUT = "Leave out invoice"
    BRING_BACK = "Bring back invoice"
    LEAVE_OUT_ROW = "Leave out this row"  # in B2C-Small, which has no invoices
    BRING_BACK_ROW = "Bring back this row"


# Errors for which leaving the invoice out is a right answer, so many can be left out together
LEAVE_OUT_TOGETHER = frozenset(
    {"Tax missing", "CGST and SGST differ", "Date before GST", "Date after the claim"}
)

ROW = "{row}"  # in the wording: the Sr. No. of the other row, known only when it's shown


@dataclass(frozen=True)
class Option:
    """A value the client can pick for the cell. An inward one has its category in the master."""

    value: str
    category: str = ""


@dataclass(frozen=True)
class Mark(Finding):
    choices: tuple[Choice, ...] = ()
    options: tuple[Option, ...] = ()
    pick: Choice | None = None  # what picking an option does. Otherwise it's put in the cell
    suggested: str = ""  # the only option, if it's likely to be right
    other_row: int | None = None
    group: str = ""  # its name in the status filter, if its own name has a figure in it


@dataclass
class RowMarks:
    errors: list[Mark] = field(default_factory=list)
    notes: list[Mark] = field(default_factory=list)
