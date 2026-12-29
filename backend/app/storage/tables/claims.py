"""Claims and their months."""

from datetime import date
from enum import StrEnum

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    UniqueConstraint,
    false,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.dates import Month, write_months
from app.storage.tables.base import Base, Editable, choice


class ClaimStatus(StrEnum):
    DRAFT = "Draft"
    EXPORTED = "Exported"
    FILED = "Filed"


class Claim(Editable, Base):
    __tablename__ = "claims"
    __table_args__ = (
        UniqueConstraint("id", "client_id"),
        CheckConstraint("NOT is_earlier OR status = 'Filed'", name="earlier_is_filed"),
    )

    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"), index=True)
    status: Mapped[ClaimStatus] = mapped_column(choice(ClaimStatus))
    is_earlier: Mapped[bool] = mapped_column(default=False)  # claimed before using the tool
    final_2b_ticked: Mapped[bool] = mapped_column(default=False)
    register_ticked: Mapped[bool] = mapped_column(default=False)

    # The client picked From and To, so the 2Bs no longer decide the months
    months_picked: Mapped[bool] = mapped_column(default=False, server_default=false())

    # The files have changed since 1A was filled
    needs_filling: Mapped[bool] = mapped_column(default=True, server_default=true())

    months: Mapped[list["ClaimMonth"]] = relationship(
        order_by="ClaimMonth.month",
        cascade="all, delete-orphan",
        passive_deletes=True,
        lazy="selectin",
    )

    @property
    def first(self) -> Month | None:
        """None until the client picks the months, or a 2B gives them."""
        return self.months[0].month if self.months else None

    @property
    def last(self) -> Month | None:
        return self.months[-1].month if self.months else None

    @property
    def title(self) -> str:
        return write_months(self.first, self.last) if self.months else "New claim"


class ClaimMonth(Base):
    """One month of a claim. The database itself refuses a month that's in two claims."""

    __tablename__ = "claim_months"
    __table_args__ = (
        UniqueConstraint("client_id", "month"),
        # The client here must be the claim's own client
        ForeignKeyConstraint(
            ["claim_id", "client_id"], ["claims.id", "claims.client_id"], ondelete="CASCADE"
        ),
    )

    claim_id: Mapped[int] = mapped_column(index=True)
    client_id: Mapped[int]
    month: Mapped[Month]
    due_date: Mapped[date | None]  # of 3B. Not needed for claims made before using the tool
