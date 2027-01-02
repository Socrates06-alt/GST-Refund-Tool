from datetime import timedelta

import pytest

from app.core.finding import Refused
from app.setup import accounts
from app.storage.database import action
from app.storage.tables import Account, SignIn

EMAIL, PASSWORD = "someone@gmail.com", "a long password"


@pytest.fixture
def account(saved):
    with action(saved) as session:
        return accounts.add_account(session, f" {EMAIL.upper()} ", PASSWORD).id


def refused(act) -> str:
    with pytest.raises(Refused) as error:
        act()
    return error.value.findings[0].name


@pytest.mark.parametrize(
    ("email", "password", "name"),
    [
        ("someone", PASSWORD, "Email invalid"),
        ("", PASSWORD, "Email invalid"),
        (EMAIL, "1234567", "Password too short"),
        (EMAIL, "1" * 201, "Password too long"),
    ],
)
def test_what_an_account_needs(session, email, password, name):
    assert refused(lambda: accounts.add_account(session, email, password)) == name


def test_an_email_is_there_once(session):
    accounts.add_account(session, EMAIL, PASSWORD)
    assert (
        refused(lambda: accounts.add_account(session, EMAIL.title(), PASSWORD)) == "Already added"
    )


def test_the_password_itself_is_never_saved(saved, account):
    with action(saved) as session:
        kept = session.get_one(Account, account).password
    assert PASSWORD not in kept
    assert kept != accounts._hash(PASSWORD)  # two people with the same one can't be told


def test_the_right_password(saved, account):
    assert accounts.check_sign_in(saved, EMAIL.title(), PASSWORD) == account


def test_a_wrong_email_and_a_wrong_password_look_the_same(saved, account):
    names = {
        refused(lambda: accounts.check_sign_in(saved, EMAIL, "wrong")),
        refused(lambda: accounts.check_sign_in(saved, "other@gmail.com", PASSWORD)),
    }
    assert names == {"Wrong email or password"}


def test_wrong_tries_have_no_limit(saved, account):
    for _ in range(7):
        name = refused(lambda: accounts.check_sign_in(saved, EMAIL, "wrong"))
        assert name == "Wrong email or password"
    assert accounts.check_sign_in(saved, EMAIL, PASSWORD) == account


def test_a_sign_in_ends(saved, account, monkeypatch):
    with action(saved) as session:
        secret = accounts.start(session, account)
    with action(saved) as session:
        assert accounts.signed_in(session, secret).id == account
        assert secret not in session.get_one(SignIn, 1).key
        now = accounts._now()
        monkeypatch.setattr(accounts, "_now", lambda: now + timedelta(days=8))
        with pytest.raises(accounts.NotSignedIn):
            accounts.signed_in(session, secret)


def test_a_new_password_signs_out_every_browser(saved, account):
    with action(saved) as session:
        secret = accounts.start(session, account)
        mine = session.get_one(Account, account)
        change = accounts.change_password
        assert refused(lambda: change(session, mine, "wrong", "another one")) == "Wrong password"
        change(session, mine, PASSWORD, "another one")
        with pytest.raises(accounts.NotSignedIn):
            accounts.signed_in(session, secret)
    assert accounts.check_sign_in(saved, EMAIL, "another one") == account


def test_on_the_server(saved, database_url, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", database_url)
    monkeypatch.setattr(accounts, "getpass", lambda _: PASSWORD)
    accounts.main("add", EMAIL)
    account = accounts.check_sign_in(saved, EMAIL, PASSWORD)
    monkeypatch.setattr(accounts, "getpass", lambda _: "another one")
    accounts.main("password", EMAIL)
    assert accounts.check_sign_in(saved, EMAIL, "another one") == account
    accounts.main("remove", EMAIL)
    with pytest.raises(SystemExit, match="No account has this email"):
        accounts.main("password", EMAIL)


def test_an_account_from_the_settings(saved, monkeypatch, caplog):
    def start_with(password: str) -> None:
        monkeypatch.setenv("ACCOUNT_PASSWORD", password)
        accounts.add_from_settings(saved)

    accounts.add_from_settings(saved)  # without any, nothing is made
    monkeypatch.setenv("ACCOUNT_EMAIL", f" {EMAIL.title()}")
    start_with("short")
    with action(saved) as session:
        assert not accounts.has_account(session)
    assert "Password too short" in caplog.text

    assert "is ready" not in caplog.text

    start_with(f" {PASSWORD}\n")  # what can't be seen at its ends isn't part of it
    assert "is ready" in caplog.text
    account = accounts.check_sign_in(saved, EMAIL, PASSWORD)
    with action(saved) as session:
        secret = accounts.start(session, account)
    start_with(PASSWORD)  # started again, no one is signed out
    with action(saved) as session:
        assert accounts.signed_in(session, secret).id == account
    start_with("another one")
    assert accounts.check_sign_in(saved, EMAIL, "another one") == account
