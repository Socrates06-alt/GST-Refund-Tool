from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.web.app import make_app
from app.web.needs import COOKIE
from app.web.worker import do_next_job
from tests.conftest import signed_in_cookie


class Browser:
    """Does what a screen does: only requests, and nothing else."""

    def __init__(self, engine, store):
        self.engine, self.store = engine, store
        self.http = TestClient(make_app(engine, store), raise_server_exceptions=False)
        self.http.cookies.set(COOKIE, signed_in_cookie(engine))

    def ask(self, method, path, expect=200, **sent):
        answer = self.http.request(method, f"/api{path}", **sent)
        assert answer.status_code == expect, answer.text
        return answer.json() if answer.content else None

    def errors(self, method, path, expect=422, **sent):
        found = self.ask(method, path, expect, **sent)
        return [(error["name"], error["line"]) for error in found["errors"]]

    def work(self):
        """The worker does all that's waiting."""
        while do_next_job(self.engine, self.store):
            pass

    def job(self, claim, method, path, **sent):
        """Gives long work, lets the worker do it, and asks how it went."""
        job = self.ask(method, claim + path, 202, **sent)
        assert job["status"] == "Waiting"
        self.work()
        return self.ask("GET", f"{claim}/jobs/{job['id']}")

    def upload(self, claim, name, content, instead_of=None, **place):
        data = {"instead_of": str(instead_of)} if instead_of else {}
        return self.job(claim, "POST", "/files", data=data | place, files={"file": (name, content)})


@pytest.fixture
def browser(saved, store, monkeypatch):
    monkeypatch.setattr("app.core.dates._now", lambda: datetime(2025, 6, 15, 10, 0))
    return Browser(saved, store)
