"""The JSON files made from a claim."""

from datetime import datetime

from sqlalchemy import ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from app.storage.tables.base import Base


class ExportedFile(Base):
    __tablename__ = "exported_files"

    claim_id: Mapped[int] = mapped_column(ForeignKey("claims.id", ondelete="CASCADE"), index=True)
    name: Mapped[str]
    stored_as: Mapped[str] = mapped_column(unique=True)
    invoices: Mapped[int]
    rows: Mapped[int]
    made_at: Mapped[datetime] = mapped_column(server_default=func.now())
