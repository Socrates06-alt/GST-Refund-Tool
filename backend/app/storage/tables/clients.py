"""Clients, and what's kept in each client box."""

from enum import StrEnum

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.lists.blocked_credit import BlockedAnswer
from app.storage.tables.base import Base, Editable, choice


class Filing(StrEnum):
    MONTHLY = "Monthly"
    QUARTERLY = "Quarterly"


class Client(Base):
    __tablename__ = "clients"

    name: Mapped[str]
    gstin: Mapped[str] = mapped_column(unique=True)
    filing: Mapped[Filing] = mapped_column(choice(Filing))


class MasterEntry(Editable, Base):
    """One row of the master. Rows with an error are kept too, for the client to correct."""

    __tablename__ = "master_entries"

    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"), index=True)
    gstin: Mapped[str]
    name: Mapped[str]
    hsn: Mapped[str]
    category: Mapped[str]


class BlockedCreditAnswer(Editable, Base):
    """The client's saved 17(5) answer for one HSN."""

    __tablename__ = "blocked_credit_answers"
    __table_args__ = (UniqueConstraint("client_id", "hsn"),)

    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    hsn: Mapped[str]
    item: Mapped[str]
    answer: Mapped[BlockedAnswer] = mapped_column(choice(BlockedAnswer))
    first_found_in: Mapped[int | None] = mapped_column(
        ForeignKey("claims.id", ondelete="SET NULL"), index=True
    )


class ItemHsn(Editable, Base):
    """The HSN of an item the client sells, from their file or once they were asked about it.

    An item can have several rows with different HSNs, for the client to keep the right one.
    """

    __tablename__ = "item_hsns"
    __table_args__ = (UniqueConstraint("client_id", "key", "hsn"),)

    client_id: Mapped[int] = mapped_column(ForeignKey("clients.id"))
    item: Mapped[str]
    key: Mapped[str]  # its name without capitals, to find it by
    hsn: Mapped[str]
    first_found_in: Mapped[int | None] = mapped_column(
        ForeignKey("claims.id", ondelete="SET NULL"), index=True
    )
