"""The inward sheet, for the shared review."""

from collections.abc import Collection

from sqlalchemy.orm import Session

from app.core.side_name import SideName
from app.inward.review.columns import COLUMNS, DETAILS, TAXES
from app.inward.review.recheck import clashing, of_suppliers, recheck
from app.inward.review.store import TABLES
from app.inward.review.suggestions import count_suggested
from app.review.side import Side
from app.storage.tables import (
    Base,
    BlockedCreditAnswer,
    Claim,
    InwardInvoice,
    InwardRow,
    MasterEntry,
)

_AMOUNTS = ("rate", "value", *TAXES)


def _with_answers(session: Session, claim: Claim, answers: Collection[Base]) -> set[int]:
    """Whether "Choose the HSN" is right for a supplier's rows depends on the master."""
    gstins = {entry.gstin for entry in answers if isinstance(entry, MasterEntry)}
    return of_suppliers(session, claim, gstins) if gstins else set()


INWARD = Side(
    name=SideName.INWARD,
    tables=TABLES,
    columns=COLUMNS,
    details=DETAILS,
    recheck=recheck,
    clashing=clashing,
    saved_in={"master": MasterEntry, "17(5) list": BlockedCreditAnswer},
    with_answers=_with_answers,
    count_suggested=count_suggested,
    searched=(InwardInvoice.name, InwardInvoice.gstin, InwardInvoice.number, InwardRow.hsn),
    left_out=InwardInvoice.left_out,
    with_field={
        "category": ("hsn",),
        "blocked": ("hsn",),
        "value": _AMOUNTS,
        "igst": _AMOUNTS,
        "cgst": _AMOUNTS,
        "sgst": _AMOUNTS,
        "total_tax": TAXES,
        "eligible": ("blocked",),
        "eligible_itc": ("blocked", "eligible", "total_tax"),
    },
    with_name={
        "Duplicate row": _AMOUNTS,  # they're added to the other row
        "Not in 2B": ("gstin",),
        "Same invoice twice": ("gstin",),
    },
)
