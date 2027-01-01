"""The outward side of 1A: its documents and their rows, in the same way as inward.py.

B2C-Small is one document for the whole claim, with a row for each HSN and rate.
"""

from datetime import date
from decimal import Decimal

from sqlalchemy import ForeignKey, Index, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.storage.tables.base import Base, Editable


class OutwardInvoice(Editable, Base):
    __tablename__ = "outward_invoices"
    __table_args__ = (
        UniqueConstraint("claim_id", "identity"),
        Index("ix_outward_invoices_number", text("upper(number)")),
    )

    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    # Always blank for B2C-Small. For others, only between removing a GSTR-1 and filling again
    document_id: Mapped[int | None] = mapped_column(
        ForeignKey("gstr1_documents.id", ondelete="SET NULL"), unique=True
    )
    identity: Mapped[list]  # which document of GSTR-1 it is, even if its number is changed later
    position: Mapped[int]

    supply_type: Mapped[str]
    document_type: Mapped[str]
    number: Mapped[str]
    date: Mapped[date | None]
    sources: Mapped[dict] = mapped_column(default=dict)
    unreadable: Mapped[dict] = mapped_column(default=dict)

    # The buyer, who isn't in 1A. The name comes from the register
    gstin: Mapped[str]
    name: Mapped[str]

    # How it was matched with the register. Blank if it wasn't
    match: Mapped[str | None]
    register_number: Mapped[str] = mapped_column(default="")
    register_gstin: Mapped[str] = mapped_column(default="")
    register_value: Mapped[Decimal | None]
    register_tax: Mapped[Decimal | None]
    totals: Mapped[str | None]
    old_rates: Mapped[list] = mapped_column(default=list)  # the register's, if GSTR-1's was used

    # The client's choices
    left_out: Mapped[bool] = mapped_column(default=False)
    match_removed: Mapped[bool] = mapped_column(default=False)


class OutwardRow(Editable, Base):
    __tablename__ = "outward_rows"

    invoice_id: Mapped[int] = mapped_column(
        ForeignKey("outward_invoices.id", ondelete="CASCADE"), index=True
    )
    position: Mapped[int]
    added: Mapped[bool] = mapped_column(default=False)  # by the client
    left_out: Mapped[bool] = mapped_column(default=False)  # only in B2C-Small, which has no bills
    items: Mapped[list] = mapped_column(default=list)  # names in the register
    groups: Mapped[list] = mapped_column(default=list)  # their stock groups
    hsn_options: Mapped[list] = mapped_column(default=list)  # the item's, if it has several

    hsn: Mapped[str]
    value: Mapped[Decimal | None]
    rate: Mapped[Decimal | None]
    igst: Mapped[Decimal | None]
    cgst: Mapped[Decimal | None]
    sgst: Mapped[Decimal | None]
    cess: Mapped[Decimal | None]
    sources: Mapped[dict] = mapped_column(default=dict)
    unreadable: Mapped[dict] = mapped_column(default=dict)

    # What the last check found. The version doesn't go up when only these change
    errors: Mapped[list] = mapped_column(default=list, server_default="[]")
    notes: Mapped[list] = mapped_column(default=list, server_default="[]")
