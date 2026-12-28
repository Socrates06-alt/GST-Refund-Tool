"""A whole claim, from adding the client to the JSON, through requests alone."""

from datetime import date

from app.export.reversals import FIELDS
from tests.export import utility
from tests.inward.review import INVOICES, SAMPLE
from tests.samples import workbooks as samples

TWO_B = samples.to_bytes(samples.gstr_2b(INVOICES, SAMPLE.notes))
REGISTER = samples.to_bytes(samples.register(SAMPLE.items))
MASTER = samples.to_bytes(samples.master(SAMPLE.master_rows))


def start(browser):
    """A client with a master, and a March claim. Gives the paths of both."""
    new = {"name": "Sample Footwear Exports", "gstin": samples.CLIENT}
    client = f"/clients/{browser.ask('POST', '/clients', 201, json=new)['id']}"
    browser.ask("POST", f"{client}/master/file", files={"file": ("m.xlsx", MASTER)})
    months = {"first": "032025", "last": "032025"}
    claim = browser.ask("POST", f"{client}/claims", 201, json=months)
    return client, f"{client}/claims/{claim['id']}"


def fill(browser, claim):
    browser.upload(claim, "GSTR-2B", "2b.xlsx", TWO_B)
    browser.upload(claim, "Purchase register", "register.xlsx", REGISTER)
    ticks = {"final_2b": True, "register_is_for_client": True}
    assert browser.ask("PUT", f"{claim}/ticks", json=ticks)["ready"]
    assert browser.job(claim, "POST", "/fill")["status"] == "Done"


def rows(browser, claim, **filters):
    return browser.ask("GET", f"{claim}/inward/rows", params=filters)["rows"]


def type_in(browser, claim, number, column, typed):
    row = rows(browser, claim, search=number)[0]
    columns = browser.ask("GET", f"{claim}/inward/columns")
    of_invoice = next(c["of_invoice"] for c in columns if c["column"] == column)
    seen = row["invoice_version" if of_invoice else "version"]
    cell = {"seen": seen, "column": column, "typed": typed}
    return browser.ask("PATCH", f"{claim}/inward/rows/{row['id']}", json=cell)


def correct(browser, claim):
    """Clears every error by typing, as a client would."""
    type_in(browser, claim, "HF-118", "hsn", "996511")
    for number in ("BP/1", "BP/CN/4"):
        type_in(browser, claim, number, "hsn", "4819")
        type_in(browser, claim, number, "category", "Inputs")
    type_in(browser, claim, "BP/2", "hsn", "4819")
    type_in(browser, claim, "BP/2", "rate", "15%")
    type_in(browser, claim, "BP/3", "hsn", "8703")
    type_in(browser, claim, "BP/3", "category", "Capital Goods")
    type_in(browser, claim, "BP/3", "blocked", "Yes")


def test_a_full_claim(browser):
    client, claim = start(browser)
    calendar = browser.ask("GET", f"{client}/claims/calendar")
    march = next(month for month in calendar if month["month"] == "032025")
    assert march["closed"]["line"] == "March 2025 is in the claim for March 2025"
    assert march["due_date"] == "2025-04-20"
    assert (calendar[0]["name"], calendar[-1]["name"]) == ("April 2017", "March 2026")

    # Upload
    screen = browser.ask("GET", f"{claim}/files")
    assert [m["error"]["line"] for m in screen["missing"]] == ["Upload March 2025"]
    assert (screen["ready"], screen["final_2b"]["shown"]) == (False, True)
    fill(browser, claim)
    screen = browser.ask("GET", f"{claim}/files")
    assert [f["name"] for f in screen["files"]] == ["2b.xlsx", "register.xlsx"]
    assert screen["files"][0]["month"] == "032025"
    assert not screen["claim"]["needs_filling"]

    # Review
    page = browser.ask("GET", f"{claim}/inward/rows")
    assert page["counts"] == {"All": 9, "Errors": 5, "Ready": 4}
    first = page["rows"][0]
    assert first["status"] == "Ready"
    assert first["cells"] == {
        "supply_type": "Inward Supplies from Registered Persons",
        "gstin": samples.NORTHGATE[1], "name": "Northgate Soles",
        "document_type": "Invoice/Bill of Entry", "number": "NS/2207", "port_code": "",
        "date": "04-03-2025", "hsn": "640620", "rate": "18", "category": "Inputs",
        "value": "48,200.00", "igst": "", "cgst": "4,338.00", "sgst": "4,338.00", "cess": "",
        "total_tax": "8,676.00", "blocked": "No", "eligible": "Yes",
        "eligible_itc": "8,676.00", "return_period": "03-2025",
    }  # fmt: skip
    answer = browser.errors("GET", f"{claim}/export/summary")
    assert answer == [("Errors still open", "Go back to Review and correct 5 rows")]
    correct(browser, claim)
    assert rows(browser, claim, only="Errors") == []

    # Export
    summary = browser.ask("GET", f"{claim}/export/summary")
    assert (summary["invoices"], summary["rows"]) == (8, 9)
    assert summary["in_1a"] == summary["in_2b"]
    version = browser.ask("GET", f"{client}/claims")[0]["version"]
    wanted = {"seen": version, "reversals": dict.fromkeys(FIELDS, "0")}
    assert browser.errors("POST", f"{claim}/export/files", json={"seen": version})[0] == (
        "Reversals missing",
        "Type them as in GSTR-3B, or 0 if there are none",
    )
    assert browser.job(claim, "POST", "/export/files", json=wanted)["status"] == "Done"
    [file] = browser.ask("GET", f"{claim}/export/files")
    answer = browser.http.get(f"/api{claim}/export/files/{file['id']}")
    assert file["name"] in answer.headers["content-disposition"]
    assert utility.errors(utility.read(answer.content), date(2025, 6, 15)) == []

    # Back in the client box
    [listed] = browser.ask("GET", "/clients")
    assert listed["latest_claim"]["status"] == "Exported"
    seen = {"seen": listed["latest_claim"]["version"]}
    filed = browser.ask("POST", f"{claim}/filed", json=seen)
    assert (filed["status"], filed["title"]) == ("Filed", "March 2025")
    row = rows(browser, claim)[0]
    cell = {"seen": row["version"], "column": "hsn", "typed": "6406"}
    path = f"{claim}/inward/rows/{row['id']}"
    assert browser.errors("PATCH", path, 409, json=cell)[0][0] == "Can't be done now"
