"""A whole claim, from adding the client to the JSON, through requests alone."""

from datetime import date

from app.export.reversals import FIELDS
from tests.export import utility
from tests.inward.review import INVOICES, SAMPLE
from tests.samples import sales
from tests.samples import workbooks as samples

TWO_B = samples.to_bytes(samples.gstr_2b(INVOICES, SAMPLE.notes))
REGISTER = samples.to_bytes(samples.register(SAMPLE.items))
OUTWARD = sales.files_of()
MASTER = samples.to_bytes(samples.master(SAMPLE.master_rows))


def start(browser):
    """A client with a master, and a March claim. Gives the paths of both."""
    new = {"name": "Sample Footwear Exports", "gstin": samples.CLIENT}
    client = f"/clients/{browser.ask('POST', '/clients', 201, json=new)['id']}"
    browser.ask("POST", f"{client}/master/file", files={"file": ("m.xlsx", MASTER)})
    claim = browser.ask("POST", f"{client}/claims", 201)
    return client, f"{client}/claims/{claim['id']}"


def fill(browser, claim):
    browser.upload(claim, "2b.xlsx", TWO_B)
    browser.upload(claim, "register.xlsx", REGISTER)
    for name, content in OUTWARD.items():
        browser.upload(claim, name, content)
    ticks = {"final_2b": True, "registers_are_for_client": True}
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
    # Upload
    screen = browser.ask("GET", f"{claim}/files")
    assert (screen["claim"]["title"], screen["months"]) == ("New claim", [])
    assert (screen["ready"], screen["final_2b"]["shown"]) == (False, False)
    fill(browser, claim)
    screen = browser.ask("GET", f"{claim}/files")
    assert [f["name"] for f in screen["files"]] == ["2b.xlsx", "register.xlsx", *OUTWARD]
    assert [f["kind"] for f in screen["files"]] == [
        "GSTR-2B", "Purchase register", "GSTR-1", "Sales register"]  # fmt: skip
    assert screen["files"][0]["month"] == "032025"
    [march] = screen["months"]
    assert (march["due_date"], march["last_day"]) == ("2025-04-20", "2027-04-20")
    assert screen["claim"]["title"] == "March 2025"
    assert browser.ask("GET", f"{client}/claims/next") == {"month": "042025"}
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
    summary = browser.ask("GET", f"{claim}/export/summary")
    assert summary["to_correct"] == {"inward": 5, "outward": 0}
    assert summary["inward"] is None
    correct(browser, claim)
    assert rows(browser, claim, only="Errors") == []

    # Export
    summary = browser.ask("GET", f"{claim}/export/summary")
    inward, outward = summary["inward"], summary["outward"]
    assert (inward["invoices"], inward["rows"]) == (8, 9)
    assert inward["in_1a"] == inward["in_2b"]
    assert (outward["invoices"], outward["rows"]) == (3, 5)
    assert outward["in_1a"] == outward["in_gstr1"]
    version = browser.ask("GET", f"{client}/claims")[0]["version"]
    wanted = {"seen": version, "reversals": dict.fromkeys(FIELDS, "0")}
    assert browser.errors("POST", f"{claim}/export/files", json={"seen": version})[0] == (
        "Reversals missing",
        "Type all eight amounts, or click No reversals",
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
