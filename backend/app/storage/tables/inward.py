"""The inward side of 1A: its invoices, their rows, and what the client changed.

An invoice's own details are saved once, however many rows it has. Each claim has its own copy
of every value, so a later change to the master or the 17(5) list can't reach it.
"""

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import ForeignKey, Index, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.storage.tables.base import Base, Editable


class InwardInvoice(Editable, Base):
    __tablename__ = "inward_invoices"
    __table_args__ = (
        UniqueConstraint("claim_id", "identity"),
        Index("ix_inward_invoices_gstin_number", "gstin", text("upper(number)")),
    )

    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    # Blank only between removing a 2B and filling again, so the client's changes aren't lost
    document_id: Mapped[int | None] = mapped_column(
        ForeignKey("two_b_documents.id", ondelete="SET NULL"), unique=True
    )
    identity: Mapped[list]  # which document of 2B it is, even if its number is changed later
    position: Mapped[int]

    supply_type: Mapped[str]
    gstin: Mapped[str]
    name: Mapped[str]
    document_type: Mapped[str]
    number: Mapped[str]
    port_code: Mapped[str]
    date: Mapped[date | None]
    return_period: Mapped[str]
    sources: Mapped[dict] = mapped_column(default=dict)  # where each value came from
    unreadable: Mapped[dict] = mapped_column(default=dict)  # typed, but not a date

    # How it was matched with the register. Blank if it wasn't
    match: Mapped[str | None]
    register_number: Mapped[str] = mapped_column(default="")
    register_value: Mapped[Decimal | None]
    register_tax: Mapped[Decimal | None]
    totals: Mapped[str | None]
    old_rates: Mapped[list] = mapped_column(default=list)

    # The client's choices
    left_out: Mapped[bool] = mapped_column(default=False)
    match_removed: Mapped[bool] = mapped_column(default=False)
    use_2b: Mapped[bool] = mapped_column(default=False)


class InwardRow(Editable, Base):
    __tablename__ = "inward_rows"

    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("inward_invoices.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int]
    added: Mapped[bool] = mapped_column(default=False)  # by the client
    items: Mapped[list] = mapped_column(default=list)  # names in the register
    fixed_asset: Mapped[bool] = mapped_column(default=False)  # the Stock Group in the register

    hsn: Mapped[str]
    rate: Mapped[Decimal | None]
    category: Mapped[str]
    value: Mapped[Decimal | None]
    igst: Mapped[Decimal | None]
    cgst: Mapped[Decimal | None]
    sgst: Mapped[Decimal | None]
    cess: Mapped[Decimal | None]
    total_tax: Mapped[Decimal | None]
    blocked: Mapped[str]
    eligible: Mapped[str]
    eligible_itc: Mapped[Decimal | None]
    sources: Mapped[dict] = mapped_column(default=dict)
    unreadable: Mapped[dict] = mapped_column(default=dict)  # typed, but not a number

    # What the last check found. The version doesn't go up when only these change
    errors: Mapped[list] = mapped_column(default=list, server_default="[]")
    notes: Mapped[list] = mapped_column(default=list, server_default="[]")


class Change(Base):
    """One action of the client in the review, with how the invoices were before it, for Undo."""

    __tablename__ = "changes"

    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    before: Mapped[list]
    added: Mapped[list]  # ids of invoices that came with this change
    answers: Mapped[list]  # what it saved in the master and the 17(5) list
    at: Mapped[datetime] = mapped_column(server_default=func.now())
