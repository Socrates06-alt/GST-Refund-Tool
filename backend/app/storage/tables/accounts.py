"""Who can sign in, and where they're signed in now."""

from datetime import datetime

from sqlalchemy import ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.storage.tables.base import Base


class Account(Base):
    __tablename__ = "accounts"

    email: Mapped[str] = mapped_column(unique=True)  # in small letters
    password: Mapped[str]  # only its hash, so no one can read it


class SignIn(Base):
    """One browser that's signed in."""

    __tablename__ = "sign_ins"

    account_id: Mapped[int] = mapped_column(
        ForeignKey("accounts.id", ondelete="CASCADE"), index=True
    )
    key: Mapped[str] = mapped_column(unique=True)  # the hash of what the browser keeps
    ends_at: Mapped[datetime]
