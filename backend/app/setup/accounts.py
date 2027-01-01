"""Signing in with an email and a password. Both are kept only in the tool's own database.

Where the tool is online, accounts are made here, so a stranger can't make one:

    python -m app.setup.accounts add name@example.com
    python -m app.setup.accounts password name@example.com
    python -m app.setup.accounts remove name@example.com

Everyone who can sign in sees every client.
"""

import hashlib
import hmac
import logging
import re
import secrets
import sys
from datetime import UTC, datetime, timedelta
from getpass import getpass

from sqlalchemy import Engine, delete, func, select
from sqlalchemy.orm import Session

from app import config
from app.core.finding import Finding, Refused, refuse_if
from app.storage.database import action, open_database
from app.storage.tables import Account, SignIn, SignInTry

STAYS = timedelta(days=7)  # then the password is asked again
MOST_TRIES, WAIT = 5, timedelta(minutes=15)
SHORTEST, LONGEST = 8, 200

EMAIL_INVALID = Finding("Email invalid", "Type it in full, such as name@gmail.com", "email")
EMAIL_USED = Finding(
    "Already added", "Sign in with it. For a new password, open new-password.bat", "email"
)
NO_SUCH_EMAIL = Finding("Not found", "No account has this email", "email")
PASSWORD_SHORT = Finding("Password too short", f"Use at least {SHORTEST} characters", "password")
PASSWORD_LONG = Finding("Password too long", f"Use at most {LONGEST} characters", "password")
# It doesn't say which of the two, so no one can find out whose email is here
WRONG = Finding("Wrong email or password", "Check both, then try again")
WRONG_OLD = Finding("Wrong password", "Type the one you use now", "old")
TOO_MANY = Finding("Too many tries", "Wait 15 minutes, then try again")

_EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")


class NotSignedIn(Exception):
    """The browser isn't signed in, or was too long ago."""


def _now() -> datetime:
    return datetime.now(UTC)


# --- Passwords ----------------------------------------------------------------------------


def _scrypt(password: str, salt: bytes) -> bytes:
    """Slow on purpose, so a stolen database doesn't give away the passwords."""
    return hashlib.scrypt(password.encode(), salt=salt, n=2**15, r=8, p=3, maxmem=2**26)


def _hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    return f"{salt.hex()}:{_scrypt(password, salt).hex()}"


def _is_right(password: str, kept: str) -> bool:
    salt, right = (bytes.fromhex(part) for part in kept.split(":"))
    return hmac.compare_digest(_scrypt(password, salt), right)


_NO_ONES = f"{'00' * 16}:{'00' * 64}"  # checked for an unknown email, so it takes as long


def _check_password(password: str) -> list[Finding]:
    if len(password) < SHORTEST:
        return [PASSWORD_SHORT]
    return [PASSWORD_LONG] if len(password) > LONGEST else []


# --- Accounts -----------------------------------------------------------------------------


def _clean(email: str) -> str:
    return email.strip().lower()


def _find(session: Session, email: str) -> Account | None:
    return session.scalar(select(Account).where(Account.email == _clean(email)))


def has_account(session: Session) -> bool:
    return session.scalar(select(Account.id).limit(1)) is not None


def add_account(session: Session, email: str, password: str) -> Account:
    findings = [] if _EMAIL.fullmatch(_clean(email)) else [EMAIL_INVALID]
    refuse_if(findings + _check_password(password))
    session.execute(select(func.pg_advisory_xact_lock(func.hashtext("accounts"))))
    if _find(session, email):
        raise Refused(EMAIL_USED)
    account = Account(email=_clean(email), password=_hash(password))
    session.add(account)
    session.flush()
    return account


def set_password(session: Session, account: Account, password: str) -> None:
    """Every browser must then sign in again."""
    refuse_if(_check_password(password))
    account.password = _hash(password)
    session.execute(delete(SignIn).where(SignIn.account_id == account.id))


def add_from_settings(engine: Engine) -> None:
    """Makes the account the settings give, or gives it that password. So a forgotten password
    is changed there too. A mistake in them is only logged, as the tool must still start.
    """
    given = config.account()
    if given is None:
        return
    email, password = given
    try:
        with action(engine) as session:
            account = _find(session, email)
            if account is None:
                add_account(session, email, password)
            elif not _is_right(password, account.password):
                set_password(session, account, password)
    except Refused as refused:
        logging.getLogger("gst").error("ACCOUNT_EMAIL or ACCOUNT_PASSWORD: %s", refused)


def change_password(session: Session, account: Account, old: str, password: str) -> None:
    if len(old) > LONGEST or not _is_right(old, account.password):
        raise Refused(WRONG_OLD)
    set_password(session, account, password)


def remove_accounts(session: Session) -> None:
    """For a forgotten password on one's own computer. The saved work stays."""
    session.execute(delete(Account))


# --- Signing in ---------------------------------------------------------------------------


def check_sign_in(engine: Engine, email: str, password: str, place: str) -> int:
    """The account with this email and password. Each try is counted before it's checked, so
    many at once don't help.
    """
    email = _clean(email)[:LONGEST]
    mine = SignInTry.email == email, SignInTry.place == place
    with action(engine) as session:
        session.execute(delete(SignInTry).where(SignInTry.at < _now() - WAIT))
        session.add(SignInTry(email=email, place=place))
        session.flush()
        if session.scalar(select(func.count()).where(*mine)) > MOST_TRIES:
            raise Refused(TOO_MANY)
    with action(engine) as session:
        account = _find(session, email)
    right = _is_right(password[: LONGEST + 1], account.password if account else _NO_ONES)
    if not (account and right):
        raise Refused(WRONG)
    with action(engine) as session:
        session.execute(delete(SignInTry).where(*mine))
    return account.id


def _key_of(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def start(session: Session, account_id: int) -> str:
    """Signs a browser in, and gives the secret it keeps."""
    session.execute(delete(SignIn).where(SignIn.ends_at < _now()))
    secret = secrets.token_urlsafe(32)
    session.add(SignIn(account_id=account_id, key=_key_of(secret), ends_at=_now() + STAYS))
    return secret


def signed_in(session: Session, secret: str | None) -> Account:
    mine = SignIn.key == _key_of(secret or ""), SignIn.ends_at > _now()
    account = session.scalar(select(Account).join(SignIn).where(*mine))
    if account is None:
        raise NotSignedIn
    return account


def end(session: Session, secret: str | None) -> None:
    session.execute(delete(SignIn).where(SignIn.key == _key_of(secret or "")))


# --- On the server ------------------------------------------------------------------------


def _ask_password() -> str:
    password = getpass(f"New password, at least {SHORTEST} characters: ")
    if getpass("The same again: ") != password:
        sys.exit("The two aren't the same. Nothing was changed.")
    return password


def main(what: str, email: str) -> None:
    try:
        with action(open_database(config.database_url())) as session:
            if what == "add":
                add_account(session, email, _ask_password())
                return
            account = _find(session, email)
            if account is None:
                raise Refused(NO_SUCH_EMAIL)
            if what == "password":
                set_password(session, account, _ask_password())
            elif what == "remove":
                session.delete(account)
            else:
                sys.exit("Use add, password or remove")
    except Refused as refused:
        sys.exit(str(refused))


if __name__ == "__main__":
    main(*sys.argv[1:])
    print("Done")
