"""Hard cases together, from the files to the JSON, for September and October 2025.

GST rates changed on 22 September 2025, so the two months have different rates.
"""

from dataclasses import replace
from datetime import date, datetime
from decimal import Decimal as D

import pytest

from app.core.dates import Month
from app.export.reversals import FIELDS
from tests.export import utility
from tests.samples import sales
from tests.samples import workbooks as samples

KESTREL, NORTHGATE = samples.KESTREL, samples.NORTHGATE
TODAY = date(2025, 12, 15)

PLAIN = samples.Invoice(NORTHGATE, "N/1", "05/09/2025", 1000, cgst=60, sgst=60)  # 12%, before
MIXED = replace(PLAIN, number="N/2", value=10000, cgst=660, sgst=660)  # 8,000 at 12%, 2,000 at 18%
CESS = replace(MIXED, number="N/3", cess=240)
REPEATED = replace(PLAIN, number="N/4")
SEPTEMBER = [PLAIN, MIXED, CESS, REPEATED]
OCTOBER = [
    samples.Invoice(KESTREL, "K/1", "06/10/2025", 5000, igst=900),
    replace(REPEATED, date="05/09/2025"),  # the supplier sent it in both months
]
# For a sale of July, so at the old rate, though 12% has ended by its own date
OLD_RATE = samples.Note(NORTHGATE, "N/CN/1", "10/10/2025", 500, cgst=30, sgst=30)


@pytest.fixture
def hard(browser, monkeypatch):
    monkeypatch.setattr("app.core.dates._now", lambda: datetime(2025, 12, 15, 10, 0))
    new = {"name": "Sample Footwear Exports", "gstin": samples.CLIENT}
    client = f"/clients/{browser.ask('POST', '/clients', 201, json=new)['id']}"
    months = {"first": "092025", "last": "102025"}
    claim = f"{client}/claims/{browser.ask('POST', f'{client}/claims', 201, json=months)['id']}"
    for name, number, invoices, notes in (
        ("September", 9, SEPTEMBER, []),
        ("October", 10, OCTOBER, [OLD_RATE]),
    ):
        for file, content in sales.files_of(Month(2025, number)).items():
            browser.upload(claim, file, content)
        book = samples.gstr_2b(invoices, notes, period=(name, "2025-26"))
        browser.upload(claim, f"{name}.xlsx", samples.to_bytes(book))
    return Hard(browser, client, claim)


class Hard:
    def __init__(self, browser, client, claim):
        self.browser, self.client, self.claim = browser, client, claim

    def fill(self, *items):
        if items:
            book = samples.to_bytes(samples.register(items))
            self.browser.upload(self.claim, "r.xlsx", book)
        ticks = {"final_2b": True, "registers_are_for_client": True}
        assert self.browser.ask("PUT", f"{self.claim}/ticks", json=ticks)["ready"]
        assert self.browser.job(self.claim, "POST", "/fill")["status"] == "Done"

    def rows(self, number):
        params = {"search": number}
        found = self.browser.ask("GET", f"{self.claim}/inward/rows", params=params)["rows"]
        return [row for row in found if row["cells"]["number"] == number]

    def errors(self, number):
        return [[error["name"] for error in row["errors"]] for row in self.rows(number)]

    def type(self, number, column, typed, place=0):
        row = self.rows(number)[place]
        cell = {"seen": row["version"], "column": column, "typed": typed}
        self.browser.ask("PATCH", f"{self.claim}/inward/rows/{row['id']}", json=cell)

    def leave_out_last(self, number):
        row = self.rows(number)[-1]
        path = f"{self.claim}/inward/invoices/{row['invoice_id']}/left-out"
        self.browser.ask("POST", path, json={"seen": row["invoice_version"], "out": True})

    def add_row(self, number, **typed):
        row = self.rows(number)[0]
        cells = {name: row["cells"][name] for name in ("gstin", "number")} | typed
        sent = {"cells": cells, "invoice_id": row["invoice_id"]}
        self.browser.ask("POST", f"{self.claim}/inward/rows", 201, json=sent)

    def export(self):
        """The summary, and the rows of the JSON. The utility must accept every one."""
        summary = self.browser.ask("GET", f"{self.claim}/export/summary")["inward"]
        version = self.browser.ask("GET", f"{self.client}/claims")[0]["version"]
        wanted = {"seen": version, "reversals": dict.fromkeys(FIELDS, "0")}
        job = self.browser.job(self.claim, "POST", "/export/files", json=wanted)
        assert job["status"] == "Done"
        [file] = self.browser.ask("GET", f"{self.claim}/export/files")
        path = f"/api{self.claim}/export/files/{file['id']}"
        statement = utility.read(self.browser.http.get(path).content)
        assert utility.errors(statement, TODAY) == []
        assert (statement["fromFp"], statement["toFp"]) == ("092025", "102025")
        return summary, utility.rows_of(statement)


def item(number, value, rate, hsn="640620", supplier=NORTHGATE, on="05/09/2025", **more):
    return samples.Item(supplier, number, on, "SOLE", hsn, value, rate, **more)


def check_totals(summary):
    signed = [(1, i) for i in [*SEPTEMBER, *OCTOBER]] + [(-1, OLD_RATE)]
    value = sum(sign * D(one.value) for sign, one in signed)
    cess = sum(sign * D(one.cess) for sign, one in signed)
    assert (D(summary["in_2b"]["value"]), D(summary["in_2b"]["cess"])) == (value, cess)
    assert D(summary["in_1a"]["value"]) == value - 1000  # the repeated one
    assert D(summary["changed_total"]["total_tax"]) == 0
    assert [one["about"]["number"] for one in summary["left_out"]] == ["N/4"]


def test_no_register_and_an_empty_master(hard):
    """Everything 2B has is filled. HSN and category are typed, and a mixed invoice is split."""
    hard.fill()
    assert hard.errors("N/1") == [["HSN missing"]]
    assert hard.errors("N/2") == [["HSN missing", "Unusual rate 13.2%"]]
    assert hard.errors("K/1") == [["HSN missing"]]
    assert hard.errors("N/CN/1") == [["HSN missing"]]  # 12% is allowed for a note
    assert "Same invoice twice" in hard.errors("N/4")[1]

    hard.type("N/1", "hsn", "640620")
    hard.type("N/1", "category", "Inputs")  # and so on every other row of this supplier
    for number in ("N/2", "N/3"):
        hard.type(number, "hsn", "640620")
        hard.type(number, "value", "8000")
        hard.type(number, "rate", "12")
        for tax in ("cgst", "sgst"):
            hard.type(number, tax, "480")
        assert "Doesn't add up to 2B" in hard.errors(number)[0]
        hard.add_row(number, hsn="6406", value="2000", rate="18", category="Inputs")
    hard.type("K/1", "hsn", "350691")
    hard.type("K/1", "category", "Inputs")
    hard.type("N/4", "hsn", "640620")
    hard.type("N/CN/1", "hsn", "640620")
    hard.leave_out_last("N/4")
    assert [row["errors"] for row in hard.rows("N/2")] == [[], []]
    summary, rows = hard.export()
    check_totals(summary)
    assert not summary["has_register"]
    assert len(rows) == 8


def test_with_a_register(hard):
    items = [
        item("N/1", 1000, 12),
        item("N/2", 8000, 12),
        item("N/2", 2000, 18, hsn="640610"),
        item("N/3", 8000, 12),
        item("N/3", 2000, 18, hsn="640610"),
        item("N/4", 1000, 12),
        item("K/1", 5000, 12, hsn="350691", supplier=KESTREL, on="06/10/2025", igst=True),
    ]
    hard.fill(*items)
    assert [row["cells"]["value"] for row in hard.rows("N/2")] == ["8,000.00", "2,000.00"]
    assert hard.rows("K/1")[0]["cells"]["rate"] == "18"  # 2B's, not the old 12% in the register
    assert all("Cess missing" in errors for errors in hard.errors("N/3"))

    hard.type("N/1", "category", "Inputs")
    hard.type("N/2", "category", "Inputs", place=1)
    hard.type("K/1", "category", "Inputs")
    hard.type("N/3", "cess", "240", place=1)
    hard.type("N/CN/1", "hsn", "640620")
    hard.leave_out_last("N/4")
    summary, rows = hard.export()
    check_totals(summary)
    [changed] = summary["rates_changed"]
    assert (changed["about"]["number"], changed["old"], changed["new"]) == ("K/1", "12%", "18%")
    [cess] = [row for row in rows if row[15]]
    assert (cess[5], cess[8], cess[15], cess[16]) == ("N/3", "640610", "240", "600")
