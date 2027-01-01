"""Nothing can be seen or changed without signing in."""

import re

import pytest
from fastapi.testclient import TestClient

from app.web.app import make_app
from app.web.needs import COOKIE

ME = {"email": "someone@gmail.com", "password": "a long password"}
OPEN = {("GET", "/api/sign-in"), ("POST", "/api/sign-in"), ("DELETE", "/api/sign-in"),
        ("POST", "/api/sign-in/new")}  # fmt: skip


@pytest.fixture
def on_own_computer(saved, store):
    return TestClient(make_app(saved, store, adds_accounts=True))


@pytest.fixture
def online(saved, store):
    return TestClient(make_app(saved, store), base_url="https://testserver")


def test_every_request_needs_it(online):
    found = {
        (method.upper(), path)
        for path, methods in online.get("/openapi.json").json()["paths"].items()
        for method in methods
    }
    assert len(found) > 40
    for method, path in found - OPEN:
        answer = online.request(method, re.sub(r"{\w+}", "1", path))
        assert (answer.status_code, method, path) == (401, method, path)
    assert found >= OPEN


def test_accounts_on_ones_own_computer(on_own_computer):
    http = on_own_computer
    assert http.get("/api/sign-in").json()["is_new"]
    short = http.post("/api/sign-in/new", json=ME | {"password": "short"})
    assert short.json()["errors"][0]["name"] == "Password too short"
    assert http.post("/api/sign-in/new", json=ME).status_code == 201
    assert http.get("/api/clients").json() == []
    http.cookies.clear()
    assert http.get("/api/sign-in").json() == {
        "email": None,
        "can_add": True,
        "is_new": False,
        "last_backup": None,
    }
    other = {"email": "stranger@gmail.com", "password": "another password"}
    assert http.post("/api/sign-in/new", json=ME).json()["errors"][0]["name"] == "Already added"
    assert http.post("/api/sign-in/new", json=other).json()["email"] == other["email"]


def test_online_a_stranger_cant_create_one(online):
    assert not online.get("/api/sign-in").json()["can_add"]
    assert online.post("/api/sign-in/new", json=ME).status_code == 401
    assert online.post("/api/sign-in", json=ME).status_code == 422


def test_signing_in_and_out(on_own_computer, online):
    on_own_computer.post("/api/sign-in/new", json=ME)
    answer = online.post("/api/sign-in", json=ME | {"email": " Someone@Gmail.com"})
    assert answer.json()["email"] == ME["email"]
    kept = answer.headers["set-cookie"].lower()
    assert all(part in kept for part in ("httponly", "samesite=strict", "secure"))
    assert online.get("/api/clients").status_code == 200

    secret = online.cookies[COOKIE]
    online.delete("/api/sign-in")
    online.cookies.set(COOKIE, secret)
    assert online.get("/api/clients").status_code == 401  # even for who copied it


def test_a_new_password_keeps_only_this_browser(on_own_computer, online):
    on_own_computer.post("/api/sign-in/new", json=ME)
    online.post("/api/sign-in", json=ME)
    wrong = online.put("/api/sign-in/password", json={"old": "wrong", "password": "another one"})
    assert wrong.json()["errors"][0]["field"] == "old"
    new = {"old": ME["password"], "password": "another one"}
    assert online.put("/api/sign-in/password", json=new).status_code == 204
    assert online.get("/api/clients").status_code == 200
    assert on_own_computer.get("/api/clients").status_code == 401


def test_when_it_was_last_backed_up(browser, tmp_path, monkeypatch):
    monkeypatch.setenv("BACKUPS_FOLDER", str(tmp_path / "backups"))
    assert browser.ask("GET", "/sign-in")["last_backup"] is None
    (tmp_path / "backups" / "2025-03-31-020000").mkdir(parents=True)
    assert browser.ask("GET", "/sign-in")["last_backup"].startswith("2025-03-31T02:00:00")
