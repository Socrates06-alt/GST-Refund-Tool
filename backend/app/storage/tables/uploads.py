"""Uploaded files and what was read from them.

The rows are exactly as read. The database refuses any change to them (see the first migration).
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.dates import Month
from app.core.document_type import DocumentType
from app.core.file_kind import FileKind
from app.storage.tables.base import Base, choice


class ClaimFile(Base):
    __tablename__ = "claim_files"

    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    kind: Mapped[FileKind | None] = mapped_column(choice(FileKind))  # None if it's neither
    name: Mapped[str]
    stored_as: Mapped[str] = mapped_column(unique=True)
    uploaded_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # Why it can't be used, if it couldn't be read. Then everything below is blank
    error_name: Mapped[str | None]
    error_line: Mapped[str | None]

    unread: Mapped[list] = mapped_column(default=list)

    # Only for a 2B
    month: Mapped[Month | None]
    gstin: Mapped[str | None]
    other_sheets: Mapped[dict] = mapped_column(default=dict)
    amendments: Mapped[list] = mapped_column(default=list)

    # Only for a register
    fingerprint: Mapped[str | None]


class _AsRead:
    """A row read from a file. The columns have the same names as in app/readers."""

    file_id: Mapped[int] = mapped_column(
        ForeignKey("claim_files.id", ondelete="CASCADE"), index=True
    )
    row: Mapped[int]
    gstin: Mapped[str]
    number: Mapped[str]
    date: Mapped[date | None]
    value: Mapped[Decimal | None]
    igst: Mapped[Decimal | None]
    cgst: Mapped[Decimal | None]
    sgst: Mapped[Decimal | None]


class TwoBDocument(_AsRead, Base):
    __tablename__ = "two_b_documents"

    sheet: Mapped[str]
    name: Mapped[str]
    type: Mapped[DocumentType | None] = mapped_column(choice(DocumentType))
    invoice_type: Mapped[str]
    reverse_charge: Mapped[bool | None]
    cess: Mapped[Decimal | None]
    itc_available: Mapped[bool | None]
    itc_to_be_reduced: Mapped[bool | None]
    declared_reduction: Mapped[Decimal | None]


class RegisterItem(_AsRead, Base):
    __tablename__ = "register_items"

    party: Mapped[str]
    item: Mapped[str]
    group: Mapped[str]
    hsn: Mapped[str]
    igst_rate: Mapped[Decimal | None]
    cgst_rate: Mapped[Decimal | None]
    sgst_rate: Mapped[Decimal | None]
