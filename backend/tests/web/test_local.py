"""The tool on one computer: no other website and no other computer can use it."""

import pytest
from fastapi.testclient import TestClient

from app.local import ADDRESS, only_this_computer
from app.web.app import make_app
from app.web.needs import COOKIE
from tests.conftest import signed_in_cookie


@pytest.fixture
def tool(saved, store):
    app = make_app(saved, store)
    only_this_computer(app)
    return TestClient(app, base_url=ADDRESS, cookies={COOKIE: signed_in_cookie(saved)})


@pytest.mark.parametrize("site", ["cross-site", "same-site"])
def test_another_website_cant_use_it(tool, site):
    from_there = {"sec-fetch-site": site}
    assert tool.get("/api/clients", headers=from_there).status_code == 403
    assert tool.post("/api/clients", json={}, headers=from_there).status_code == 403
    assert tool.get("/", headers=from_there).status_code == 200  # a link to the tool still opens


def test_its_own_screens_can(tool):
    for headers in ({"sec-fetch-site": "same-origin"}, {}):
        assert tool.get("/api/clients", headers=headers).json() == []


def test_only_by_its_own_address(tool):
    assert tool.get("/api/clients", headers={"host": "elsewhere.example"}).status_code == 400
