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
    # Where on the screen it was uploaded, if it was in a place. Its error is shown there
    place: Mapped[FileKind | None] = mapped_column(choice(FileKind, "place"))
    place_month: Mapped[Month | None]
    name: Mapped[str]
    stored_as: Mapped[str] = mapped_column(unique=True)
    uploaded_at: Mapped[datetime] = mapped_column(server_default=func.now())

    # Why it can't be used, if it couldn't be read. Then everything below is blank
    error_name: Mapped[str | None]
    error_line: Mapped[str | None]

    unread: Mapped[list] = mapped_column(default=list)

    # Only for a file of the portal
    month: Mapped[Month | None]
    gstin: Mapped[str | None]
    amendments: Mapped[list] = mapped_column(default=list)
    other_sheets: Mapped[dict] = mapped_column(default=dict)  # of a 2B
    other_tables: Mapped[list] = mapped_column(default=list, server_default="[]")  # of a GSTR-1
    figures: Mapped[dict] = mapped_column(default=dict, server_default="{}")  # of a 3B, by row

    # Only for a register
    fingerprint: Mapped[str | None]


class _InFile:
    """Read from a file. The columns have the same names as in app/readers."""

    file_id: Mapped[int] = mapped_column(
        ForeignKey("claim_files.id", ondelete="CASCADE"), index=True
    )
    row: Mapped[int]


class _Numbered:
    gstin: Mapped[str]
    number: Mapped[str]
    date: Mapped[date | None]


class _Amounts:
    value: Mapped[Decimal | None]
    igst: Mapped[Decimal | None]
    cgst: Mapped[Decimal | None]
    sgst: Mapped[Decimal | None]


class TwoBDocument(_InFile, _Numbered, _Amounts, Base):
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


class RegisterItem(_InFile, _Numbered, _Amounts, Base):
    """A line of a purchase or sales register. Its file says which."""

    __tablename__ = "register_items"

    party: Mapped[str]
    item: Mapped[str]
    group: Mapped[str]
    hsn: Mapped[str]
    igst_rate: Mapped[Decimal | None]
    cgst_rate: Mapped[Decimal | None]
    sgst_rate: Mapped[Decimal | None]


class Gstr1Document(_InFile, _Numbered, Base):
    """An invoice or a note. Its amounts are in its lines."""

    __tablename__ = "gstr1_documents"

    section: Mapped[str]
    type: Mapped[DocumentType | None] = mapped_column(choice(DocumentType))


class Gstr1Line(_Amounts, Base):
    """What a document has at one tax rate."""

    __tablename__ = "gstr1_lines"

    document_id: Mapped[int] = mapped_column(
        ForeignKey("gstr1_documents.id", ondelete="CASCADE"), index=True
    )
    rate: Mapped[Decimal | None]
    cess: Mapped[Decimal | None]


class Gstr1Small(_InFile, _Amounts, Base):
    """A total of the sales without a GSTIN, which GSTR-1 gives without documents."""

    __tablename__ = "gstr1_small"

    place: Mapped[str]
    rate: Mapped[Decimal | None]
    cess: Mapped[Decimal | None]
