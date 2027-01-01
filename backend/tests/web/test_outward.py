"""The requests of the outward side. Those it shares with inward are in the other tests."""

from dataclasses import replace

import pytest

from tests.samples import sales
from tests.samples import workbooks as samples
from tests.samples.sales import ASTER, CASH, GLUE, SANDAL_A, Sale
from tests.web.test_full_claim import start

NAMELESS = replace(SANDAL_A, name="SANDAL C", hsn="")


@pytest.fixture
def claim(browser):
    """An HSN to accept, a bill at another value in the register, and two rows of B2C-Small."""
    bills = [
        Sale(ASTER, "SF/1", "04-03-2025", (SANDAL_A,)),
        Sale(ASTER, "SF/2", "05-03-2025", (NAMELESS,)),
        Sale(ASTER, "SF/3", "06-03-2025", (SANDAL_A,)),
    ]
    books = [
        *bills[:2],
        replace(bills[2], lines=(replace(SANDAL_A, amount=900),)),
        Sale(CASH, "C/1", "05-03-2025", (SANDAL_A, GLUE)),
    ]
    small = [sales.small(1000, 12), sales.small(500, 18)]
    _, claim = start(browser)
    browser.upload(claim, "2b.xlsx", samples.to_bytes(samples.gstr_2b([])))
    browser.upload(claim, "r1.json", sales.to_json(sales.gstr_1(bills, small)))
    browser.upload(claim, "sales.xlsx", samples.to_bytes(sales.sales_register(books)))
    ticks = {"final_2b": True, "registers_are_for_client": True}
    assert browser.ask("PUT", f"{claim}/ticks", json=ticks)["ready"]
    assert browser.job(claim, "POST", "/fill")["status"] == "Done"
    return claim


def page(browser, claim, **filters):
    return browser.ask("GET", f"{claim}/outward/rows", params=filters)


def test_the_page(browser, claim):
    columns = browser.ask("GET", f"{claim}/outward/columns")
    assert [c["name"] for c in columns][-6:] == [
        "Taxable Value", "Tax Rate", "Integrated Tax", "Central Tax", "State/UT Tax", "Cess",
    ]  # fmt: skip
    shown = page(browser, claim)
    assert shown["counts"] == {"All": 5, "Errors": 2, "Ready": 3}
    assert shown["suggestions"] == 1
    wrong, _ = page(browser, claim, only="Errors")["rows"]
    [error] = wrong["errors"]
    assert (error["name"], error["field"], error["suggested"]) == ("HSN missing", "hsn", "640299")
    assert [row["alone"] for row in shown["rows"]] == [False] * 3 + [True] * 2


def test_using_the_suggestions(browser, claim):
    [offer] = browser.ask("GET", f"{claim}/outward/suggestions")
    assert (offer["hsns"], len(offer["numbers"])) == (["640299"], 1)
    picked = {"picked": {offer["key"]: "640299"}}
    done = browser.ask("POST", f"{claim}/outward/suggestions", json=picked)
    assert (done["counts"]["Errors"], done["suggestions"]) == (1, 0)
    assert done["saved_in"] == ["Items"]
    undone = browser.ask("POST", f"{claim}/outward/undo", json={"change": done["last_change"]})
    assert undone["counts"]["Errors"] == 2


def test_a_choice_is_for_a_row(browser, claim):
    other, row = page(browser, claim, only="Errors")["rows"]
    [error] = row["errors"]
    assert error["name"] == "Doesn't add up to GSTR-1"
    picked = {"seen": row["invoice_version"], "choice": error["choices"][0], "row_id": row["id"]}
    path = f"{claim}/outward/invoices/{row['invoice_id']}/choice"
    browser.errors("POST", path, 409, json=picked | {"row_id": other["id"]})
    done = browser.ask("POST", path, json=picked)
    assert [r["cells"]["value"] for r in done["rows"]] == ["1,000.00"]
    assert done["counts"]["Errors"] == 1


def test_leaving_out_a_row_of_b2c_small(browser, claim):
    row = page(browser, claim)["rows"][-1]
    path = f"{claim}/outward/rows/{row['id']}/left-out"
    done = browser.ask("POST", path, json={"seen": row["version"], "out": True})
    assert [r["left_out"] for r in done["rows"]] == [False, True]
    assert browser.errors("POST", path, 409, json={"seen": row["version"], "out": False}) == [
        ("Changed by someone else", "See the new value, then change it again")
    ]


def test_a_column_of_the_other_side(browser, claim):
    row = page(browser, claim)["rows"][0]
    cell = {"seen": row["version"], "column": "blocked", "typed": "Yes"}
    browser.errors("PATCH", f"{claim}/outward/rows/{row['id']}", 400, json=cell)
    browser.errors("POST", f"{claim}/outward/rows", 400, json={"cells": {"blocked": "Yes"}})
