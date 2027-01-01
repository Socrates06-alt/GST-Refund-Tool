"""Compares the value of each HSN in the outward rows with the HSN summary of GSTR-1.

A difference is only shown. No row is changed to match it, and the client can go on.
"""

from collections import defaultdict
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.file_kind import FileKind
from app.core.money import ZERO, agree, to_paisa
from app.export.summary import sign
from app.storage.tables import (
    Claim,
    ClaimFile,
    Gstr1Document,
    Gstr1Small,
    OutwardInvoice,
    OutwardRow,
)


@dataclass(frozen=True)
class HsnLine:
    hsn: str  # blank for the rows that have none yet
    in_gstr1: Decimal
    in_1a: Decimal
    agrees: bool  # within ₹1
    has_rows: bool  # even if they add up to 0


def check_hsns(session: Session, claim: Claim, files: Sequence[ClaimFile]) -> list[HsnLine]:
    """For the whole claim, as 1A has one B2C-Small for all its months. Those that differ are first.

    None if a month has sales but no HSN summary, as then nothing would agree.
    """
    returns = [file for file in files if file.kind is FileKind.GSTR_1 and not file.error_name]
    if not any(file.figures for file in returns) or any(
        _has_sales(session, file) for file in returns if not file.figures
    ):
        return []
    filed: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for file in returns:
        for hsn, value in file.figures.items():
            filed[hsn] += Decimal(value)
    ours: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for hsn, value in _in_rows(session, claim).items():
        ours[same_hsn(hsn, filed)] += value
    lines = [
        HsnLine(
            hsn,
            theirs := to_paisa(filed.get(hsn, ZERO)),
            mine := to_paisa(ours.get(hsn, ZERO)),
            agree(theirs, mine),
            hsn in ours,
        )
        for hsn in sorted({*filed, *ours})
        if hsn or hsn in ours
    ]
    return sorted(lines, key=lambda line: line.agrees)


def same_hsn(hsn: str, filed: Collection[str]) -> str:
    """The one in the summary it's counted under, as one may have 4 digits and the other 8.

    It's itself if the summary has none like it, or several that it could be.
    """
    if not hsn or hsn in filed:
        return hsn
    if shorter := [one for one in filed if hsn.startswith(one)]:
        return max(shorter, key=len)
    longer = [one for one in filed if one.startswith(hsn)]
    return longer[0] if len(longer) == 1 else hsn


def _in_rows(session: Session, claim: Claim) -> Mapping[str, Decimal]:
    """Credit notes are subtracted, as in the summary."""
    document, row = OutwardInvoice, OutwardRow
    query = (
        select(row.hsn, document.document_type, func.sum(row.value))
        .join(document, document.id == row.invoice_id)
        .where(document.claim_id == claim.id, ~document.left_out, ~row.left_out)
        .group_by(row.hsn, document.document_type)
    )
    found: dict[str, Decimal] = defaultdict(lambda: ZERO)
    for hsn, document_type, value in session.execute(query):
        found[hsn] += sign(document_type) * (value or ZERO)
    return found


def _has_sales(session: Session, file: ClaimFile) -> bool:
    return any(
        session.scalar(select(table.id).where(table.file_id == file.id).limit(1))
        for table in (Gstr1Document, Gstr1Small)
    )
