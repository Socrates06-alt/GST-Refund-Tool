"""Each kind of request, and how errors reach the screens."""

import re

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.explain import explain
from app.export.reversals import FIELDS
from app.storage.database import action, open_database
from app.storage.tables import Failure
from app.web.app import make_app
from tests.samples import workbooks as samples
from tests.web.test_full_claim import correct, fill, rows, start, type_in

NO_GSTIN = {"name": "", "gstin": ""}


@pytest.fixture
def claim(browser):
    _, claim = start(browser)
    fill(browser, claim)
    return claim


def test_removing_a_client(browser, claim):
    client = claim.split("/claims")[0]
    browser.ask("DELETE", client, 204)
    assert browser.ask("GET", "/clients") == []
    assert browser.errors("GET", f"{claim}/files", 404)[0][0] == "Not found"
    browser.errors("DELETE", client, 404)
    assert list(browser.store.folder.iterdir()) == []


# --- Errors -------------------------------------------------------------------------------


def test_every_error_comes_with_its_cell(browser):
    found = browser.ask("POST", "/clients", 422, json=NO_GSTIN)
    assert found == {
        "errors": [
            {
                "name": "Name missing",
                "line": "Type the GST name",
                "field": "name",
                "why": explain("Name missing"),
            },
            {
                "name": "GSTIN missing",
                "line": "Type all 15 characters",
                "field": "gstin",
                "why": explain("GSTIN missing"),
            },
        ],
        "reference": None,
    }


def test_what_isnt_there(browser):
    assert browser.errors("GET", "/clients/9", 404)[0][0] == "Not found"
    assert browser.errors("GET", "/nowhere", 404)[0][0] == "Something went wrong"


@pytest.mark.parametrize("months", [{"first": "132025"}, {"first": 5}, []])
def test_a_request_the_screens_never_send(browser, months):
    client, _ = start(browser)
    refresh = [("Something went wrong", "Refresh the page and try again")]
    assert browser.errors("POST", f"{client}/claims/earlier", 400, json=months) == refresh


def test_when_the_tool_breaks(browser, saved, monkeypatch):
    def broken(*_):
        raise KeyError("not for the client to see")

    monkeypatch.setattr("app.web.routes.clients.list_clients", broken)
    answer = browser.ask("GET", "/clients", 500)
    assert answer["errors"][0]["line"] == "Your saved work is safe. Try again"
    with action(saved) as session:
        failure = session.scalar(select(Failure))
        assert failure.id == answer["reference"]
        assert failure.place == "GET /api/clients"
        assert "not for the client to see" in failure.details
    assert "not for the client" not in str(answer)


def test_when_the_database_is_down(store):
    engine = open_database("postgresql+psycopg://nobody@127.0.0.1:1/none")
    http = TestClient(make_app(engine, store), raise_server_exceptions=False)
    answer = http.get("/api/clients")
    assert (answer.status_code, answer.json()["reference"]) == (500, None)
    assert answer.json()["errors"][0]["name"] == "Something went wrong"


def test_nothing_of_another_client(browser, claim):
    """Every request about a claim, sent for a client it isn't of."""
    new = {"name": "Maple Bag Makers", "gstin": samples.OTHER_CLIENT}
    other = browser.ask("POST", "/clients", 201, json=new)["id"]
    number = claim.split("/")[-1]
    row = rows(browser, claim)[0]
    ids = {"client_id": other, "claim_id": number, "row_id": row["id"], "job_id": 1,
           "invoice_id": row["invoice_id"], "file_id": 1}  # fmt: skip
    bodies = {
        "ticks": {"final_2b": True, "registers_are_for_client": True},
        "undo": {"change": 1},
        "due-date": {"month": "032025"},
        "months": {"first": "032025", "last": "032025"},
        "left-out": {"seen": 1, "out": True, "statuses": ["Tax missing"], "count": 1},
        "choice": {"seen": 1, "choice": "Use 2B's amounts"},
        "{claim_id}": {"seen": 1, "first": "012025", "last": "012025"},
        "{row_id}": {"seen": 1, "column": "hsn", "typed": "4819"},
        "files": {"seen": 1, "reversals": dict.fromkeys(FIELDS, "0")},
        "rows": {"cells": {}},
        "try": {"cells": {}, "seen": 1, "items": [{}, {}]},
        "split": {"seen": 1, "items": [{}, {}]},
        "suggestions": {"picked": {}},
        "correction": {"seen": 1, "part": "tax"},
    }
    tried = 0
    for path, methods in browser.http.get("/openapi.json").json()["paths"].items():
        if "{claim_id}" not in path or path.endswith("/columns"):
            continue
        end = path.split("/")[-1]
        for method in methods:
            sent = {"params": {"seen": 1}} if method == "delete" else {}
            if method in ("post", "put", "patch"):
                sent = {"json": bodies.get(end, {"seen": 1})}
            if method == "post" and path.endswith("{claim_id}/files"):
                sent = {"files": {"file": ("a.xlsx", b"x")}}
            answer = browser.http.request(
                method, re.sub(r"{(\w+)}", lambda m: str(ids[m[1]]), path), **sent
            )
            assert answer.status_code == 404, (method, path, answer.text)
            tried += 1
    assert tried == 48
    assert rows(browser, claim)[0] == row
    assert len(list(browser.store.folder.iterdir())) == 4


# --- Client box ---------------------------------------------------------------------------


def test_searching_clients(browser):
    start(browser)
    new = {"name": "Maple Bag Makers", "gstin": samples.OTHER_CLIENT.lower()}
    browser.ask("POST", "/clients", 201, json=new)

    def names(search):
        return [c["name"] for c in browser.ask("GET", "/clients", params={"search": search})]

    assert names("") == ["Maple Bag Makers", "Sample Footwear Exports"]
    assert names("foot") == ["Sample Footwear Exports"]
    assert names(samples.OTHER_CLIENT[:6].lower()) == ["Maple Bag Makers"]
    assert names("%") == []


def test_the_master(browser):
    client, _ = start(browser)
    master = f"{client}/master"
    row = {"gstin": samples.BLUEFERN[1], "name": "Bluefern", "hsn": "48 19", "category": "x"}
    assert browser.errors("POST", master, json=row)[0][0] == "Category missing"
    assert len(browser.ask("GET", master)) == 3  # not added until it's right
    row["category"] = "capital goods"
    added = browser.ask("POST", master, 201, json=row)[-1]
    assert browser.errors("POST", master, json=row | {"category": "Inputs"}) == [
        (
            "Already in the master",
            "This supplier's HSN is there as Capital Goods. Change that row instead",
        )
    ]
    path = f"{master}/{added['id']}"
    changed = row | {"category": "inputs", "seen": added["version"]}
    saved = browser.ask("PUT", path, json=changed)[-1]
    assert (saved["errors"], saved["category"]) == ([], "Inputs")
    assert browser.errors("PUT", path, 409, json=changed) == [
        ("Changed by someone else", "See the new value, then change it again")
    ]
    left = browser.ask("DELETE", path, params={"seen": saved["version"]})
    assert left == browser.ask("GET", master)
    assert len(left) == 3
    wrong = {"file": ("m.xlsx", b"not Excel")}
    assert browser.errors("POST", f"{master}/file", files=wrong) == [
        ("Can't read the file", "Upload an Excel file without a password")
    ]


def test_the_17_5_list(browser, claim):
    client = claim.split("/claims")[0]
    path = f"{client}/blocked-credit"
    type_in(browser, claim, "BP/3", "hsn", "8703")
    done = type_in(browser, claim, "BP/3", "blocked", "Yes")
    assert done["saved_in"] == ["17(5) list"]
    [answer] = browser.ask("GET", path)
    assert (answer["hsn"], answer["answer"], answer["first_found_in"]) == (
        "8703", "Yes", "March 2025",
    )  # fmt: skip
    assert browser.errors("POST", path, json={"hsn": "8703", "answer": "No"})[0][0] == (
        "Already in the list"
    )
    new = browser.ask("POST", path, 201, json={"hsn": "9963", "answer": "Partially"})
    changed = {"hsn": "9963", "answer": "No", "seen": new["version"]}
    new = browser.ask("PUT", f"{path}/{new['id']}", json=changed)
    browser.ask("DELETE", f"{path}/{new['id']}", 204, params={"seen": new["version"]})
    assert browser.ask("GET", path) == [answer]


def test_earlier_claims_and_statuses(browser):
    client, claim = start(browser)
    claims = f"{client}/claims"
    months = {"first": "012025", "last": "022025"}
    earlier = browser.ask("POST", f"{claims}/earlier", 201, json=months)
    assert (earlier["title"], earlier["status"]) == ("January 2025 to February 2025", "Filed")
    path = f"{claims}/earlier/{earlier['id']}"
    changed = browser.ask("PUT", path, json={"first": "012025", "last": "012025", "seen": 1})
    assert changed["title"] == "January 2025"
    assert browser.errors("POST", f"{claims}/earlier", json=months)[0] == (
        "Already claimed",
        "Pick other months, or check the January 2025 claim",
    )
    assert browser.errors("POST", f"{claims}/earlier", json={})[0][0] == "Month missing"
    version = {"seen": browser.ask("GET", claims)[0]["version"]}
    for wrong in ("open-again", "filed", "not-filed"):
        assert browser.errors("POST", f"{claim}/{wrong}", 409, json=version)
    browser.ask("DELETE", claim, 204, params=version)
    assert [c["id"] for c in browser.ask("GET", claims)] == [earlier["id"]]


def test_the_last_day_to_claim(browser):
    _, claim = start(browser)
    book = samples.to_bytes(samples.gstr_2b(period=("April", "2023-24")))
    browser.upload(claim, "2b.xlsx", book)
    [month] = browser.ask("GET", f"{claim}/files")["months"]
    assert (month["last_day"], month["error"]["name"]) == ("2025-05-20", "Time limit over")

    def change(due_date):
        new = {"month": "042023", "due_date": due_date}
        [month] = browser.ask("PUT", f"{claim}/due-date", json=new)["months"]
        assert month["due_changed"] is (due_date != "2023-05-20")
        return month["last_day"], month["error"] and month["error"]["name"]

    assert not month["due_changed"]
    assert change("2023-05-20") == ("2025-05-20", "Time limit over")
    assert change("2023-07-20") == ("2025-07-20", None)
    assert change(None) == (None, "Due date missing")
    browser.ask("PUT", f"{claim}/due-date", 404, json={"month": "052023", "due_date": None})


def test_the_screens_are_served(browser):
    page = browser.http.get("/")
    assert "GST refund tool" in page.text
    assert page.headers["cache-control"] == "no-cache"
    assert "javascript" in browser.http.get("/app/main.js").headers["content-type"]
    assert browser.http.get("/../backend/pyproject.toml").status_code == 404


# --- Review -------------------------------------------------------------------------------


def test_filter_search_and_pages(browser, claim):
    page = browser.ask(
        "GET", f"{claim}/inward/rows", params={"only": "Errors", "start": 1, "limit": 2}
    )
    assert ([r["serial"] for r in page["rows"]], page["found"]) == ([6, 7], 5)
    assert [r["serial"] for r in rows(browser, claim, search="bluefern")] == [6, 7, 8, 9]


def test_a_change_gives_back_what_to_show(browser, claim):
    done = type_in(browser, claim, "BP/1", "hsn", "4819")
    assert done["counts"]["Errors"] == 5
    done = type_in(browser, claim, "BP/1", "category", "Inputs")
    assert (done["counts"]["Errors"], done["saved_in"]) == (4, ["master"])
    assert "Ready" in [row["status"] for row in done["rows"]]
    assert type_in(browser, claim, "BP/1", "category", "Inputs")["rows"] == []  # nothing new
    undone = browser.ask("POST", f"{claim}/inward/undo", json={"change": done["last_change"]})
    assert undone["counts"]["Errors"] == 5


def test_what_was_typed_wrongly_is_shown(browser, claim):
    row = type_in(browser, claim, "BP/1", "value", "a lot")["rows"][0]
    assert row["cells"]["value"] == "a lot"
    assert "value" in [error["field"] for error in row["errors"]]


def test_adding_and_leaving_out(browser, claim):
    below = rows(browser, claim, search="BP/2")[0]
    typed = {"gstin": samples.BLUEFERN[1], "number": "BP/2", "hsn": "4819", "value": "4000"}
    tried = browser.ask("POST", f"{claim}/inward/rows/try", json={"cells": typed | {"rate": "12"}})
    assert tried["invoice"] == "Bluefern Packaging, Invoice/Bill of Entry, 05-03-2025"
    assert (tried["cells"]["value"], tried["cells"]["cgst"]) == ("4,000.00", "240.00")
    nothing = browser.ask("POST", f"{claim}/inward/rows/try", json={"cells": {}})
    assert nothing == {"invoice": "", "cells": {}}
    refused = browser.errors("POST", f"{claim}/inward/rows", json={"cells": typed})
    assert [name for name, _ in refused] == ["Rate missing", "Category missing"]
    typed |= {"rate": "12", "category": "Inputs"}
    done = browser.ask("POST", f"{claim}/inward/rows", 201, json={"cells": typed})
    done["rows"] = [r for r in done["rows"] if r["cells"]["number"] == "BP/2"]
    assert (done["row"], done["joined"]) == (done["rows"][1]["id"], False)
    assert [r["added"] for r in done["rows"]] == [False, True]
    new = done["rows"][1]
    path = f"{claim}/inward/rows/{new['id']}"
    assert new["choices"] == ["Remove this row"]
    done = browser.ask("DELETE", path, params={"seen": new["version"]})
    assert below["id"] in [r["id"] for r in done["rows"]]

    invoice = rows(browser, claim, search="BP/2")[0]
    path = f"{claim}/inward/invoices/{invoice['invoice_id']}/left-out"
    sent = {"seen": invoice["invoice_version"], "out": True}
    [row] = browser.ask("POST", path, json=sent)["rows"]
    assert (row["status"], row["choices"]) == ("Left out", ["Bring back invoice"])
    assert browser.errors("POST", path, 409, json=sent)[0][0] == "Changed by someone else"


def test_recheck(browser, claim):
    """What was added to the master meanwhile is filled, and can be undone."""
    client = claim.split("/claims")[0]
    type_in(browser, claim, "HF-118", "hsn", "640620")
    assert rows(browser, claim, search="HF-118")[0]["status"] == "Category missing"
    new = {"gstin": samples.HARBOUR[1], "hsn": "640620", "category": "Inputs"}
    browser.ask("POST", f"{client}/master", 201, json=new)
    assert rows(browser, claim, search="HF-118")[0]["status"] == "Category missing"
    assert browser.ask("POST", f"{claim}/inward/recheck") == {"filled": 1}
    [row] = rows(browser, claim, search="HF-118")
    assert (row["status"], row["cells"]["category"]) == ("Ready", "Inputs")
    assert browser.ask("POST", f"{claim}/inward/recheck") == {"filled": 0}
    last = browser.ask("GET", f"{claim}/inward/rows")["last_change"]
    browser.ask("POST", f"{claim}/inward/undo", json={"change": last})
    assert rows(browser, claim, search="HF-118")[0]["cells"]["category"] == ""


def test_a_choice(browser, claim):
    type_in(browser, claim, "BP/1", "name", "Bluefern")
    row = rows(browser, claim, search="BP/1")[0]
    [note] = row["notes"]
    why = "Name of Supplier is Bluefern Packaging in 2B, and was changed here to Bluefern."
    assert (note["name"], note["why"]) == ("Changed from 2B", why)
    path = f"{claim}/inward/invoices/{row['invoice_id']}/choice"
    sent = {"seen": row["invoice_version"], "choice": note["choices"][0]}
    [row] = browser.ask("POST", path, json=sent)["rows"]
    assert (row["cells"]["name"], row["notes"]) == ("Bluefern Packaging", [])


def test_an_option_that_isnt_in_the_dropdown(browser, claim):
    columns = {c["column"]: c for c in browser.ask("GET", f"{claim}/inward/columns")}
    assert len(columns) == 20
    assert columns["category"]["options"] == ["Inputs", "Input Services", "Capital Goods"]
    row = rows(browser, claim)[0]
    cell = {"seen": row["version"], "column": "category", "typed": "Goods"}
    browser.errors("PATCH", f"{claim}/inward/rows/{row['id']}", 400, json=cell)


def test_opening_the_review_checks_again(browser, claim):
    correct(browser, claim)
    client = claim.split("/claims")[0]
    for entry in browser.ask("GET", f"{client}/master"):
        browser.ask("DELETE", f"{client}/master/{entry['id']}", params={"seen": entry["version"]})
    opened = browser.ask("POST", f"{claim}/inward/open?only=Errors")
    assert opened == browser.ask("GET", f"{claim}/inward/rows", params={"only": "Errors"})
    assert opened["rows"] == []


# --- Export -------------------------------------------------------------------------------


def test_files_arent_offered_once_opened_again(browser, claim):
    correct(browser, claim)
    client = claim.split("/claims")[0]

    def version():
        return browser.ask("GET", f"{client}/claims")[0]["version"]

    wanted = {"seen": version(), "reversals": dict.fromkeys(FIELDS, "0")}
    browser.job(claim, "POST", "/export/files", json=wanted)
    [file] = browser.ask("GET", f"{claim}/export/files")
    browser.errors("POST", f"{claim}/export/files", 409, json=wanted)
    browser.ask("POST", f"{claim}/open-again", json={"seen": version()})
    assert browser.ask("GET", f"{claim}/export/files") == []
    browser.errors("GET", f"{claim}/export/files/{file['id']}", 409)


def test_an_error_found_while_making_the_json(browser, claim):
    wanted = {"seen": 1, "reversals": dict.fromkeys(FIELDS, "0")}
    job = browser.job(claim, "POST", "/export/files", json=wanted)
    assert job["status"] == "Failed"
    assert job["errors"][0]["line"] == "Correct 5 rows in Review"
