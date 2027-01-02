"""What each side of a claim was last checked with."""

from sqlalchemy import ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.side_name import SideName
from app.storage.tables.base import Base, choice


class LastCheck(Base):
    __tablename__ = "last_checks"
    __table_args__ = (UniqueConstraint("claim_id", "side"),)

    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"))
    side: Mapped[SideName] = mapped_column(choice(SideName))
    made_on: Mapped[str]  # a short text that's different once anything the checks use is
