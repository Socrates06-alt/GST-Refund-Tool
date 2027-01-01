"""What the client changed in the review."""

from datetime import datetime

from sqlalchemy import ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.side_name import SideName
from app.storage.tables.base import Base, choice


class Change(Base):
    """One action of the client in the review, with how the invoices were before it, for Undo."""

    __tablename__ = "changes"

    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    side: Mapped[SideName] = mapped_column(choice(SideName))
    before: Mapped[list]
    added: Mapped[list]  # ids of invoices that came with this change
    answers: Mapped[list]  # what it saved in the client's lists
    at: Mapped[datetime] = mapped_column(server_default=func.now())
