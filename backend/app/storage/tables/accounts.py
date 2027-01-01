"""Who can sign in, and where they're signed in now."""

from datetime import datetime

from sqlalchemy import ForeignKey, func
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


class SignInTry(Base):
    """A wrong password, kept a few minutes so passwords can't be guessed."""

    __tablename__ = "sign_in_tries"

    email: Mapped[str]
    place: Mapped[str]  # the internet address it came from
    at: Mapped[datetime] = mapped_column(server_default=func.now(), index=True)
