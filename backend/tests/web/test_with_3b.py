"""GSTR-3B beside the other files, and beside 1A. Everything through requests, as a client does."""

from dataclasses import replace

import pytest

from app.core.dates import Month
from tests.inward.review import INVOICES, SAMPLE
from tests.samples import sales
from tests.samples import workbooks as samples
from tests.samples.gstr_3b import gstr_3b
from tests.samples.sales import ASTER, BIRCH, CREDIT, SANDAL_A, Sale
from tests.web.test_full_claim import correct, fill, start

OTHER, RC_ITC, RC_VALUE, RC_TAX = (
    "ITC on all other purchases", "ITC claimed on reverse charge",
    "Taxable value under reverse charge", "Tax payable under reverse charge",
)  # fmt: skip
REVERSED = "ITC reversed under section 17(5)"
SALES_VALUE, SALES_TAX = "Taxable value of sales", "Tax on sales"
HEADS = ("igst", "cgst", "sgst", "cess")


def taxes(documents, sign=1):
    return [sign * sum(getattr(one, head) for one in documents) for head in HEADS]


def added(*each):
    return [round(sum(amounts), 2) for amounts in zip(*each, strict=True)]


RC = [one for one in INVOICES if one.reverse_charge == "Yes"]
REST = [one for one in INVOICES if one.reverse_charge == "No"]
ITC = added(taxes(REST), taxes(SAMPLE.notes, -1))
OUT = [
    round(sum(line.get(name, 0) for sale in sales.march() for line in sale.rates), 2)
    for name in ("txval", "iamt", "camt", "samt", "csamt")
]
RIGHT = {
    "sales": OUT,
    "reverse_charge": [sum(one.value for one in RC), *taxes(RC)],
    "reverse_charge_itc": taxes(RC),
    "other_itc": ITC,
}


def checks(screen, month="March 2025"):
    """What each line has: in 3B, in 1A or until then in the file, and whether they agree."""
    [found] = [one for one in screen["with_3b"] if one["month"] == month]
    return {
        line["name"]: (
            float(line["in_3b"]),
            float(line["in_file"] if line["in_1a"] is None else line["in_1a"]),
            line["agrees"],
        )
        for side in found["sides"]
        for line in side["lines"]
    }


def files(browser, claim):
    return browser.ask("GET", f"{claim}/files")


def summary(browser, claim):
    return browser.ask("GET", f"{claim}/export/summary")


@pytest.fixture
def claim(browser):
    _, claim = start(browser)
    return claim


def test_it_agrees_with_the_files_and_then_with_1a(browser, claim):
    fill(browser, claim)
    assert files(browser, claim)["with_3b"] == []
    browser.upload(claim, "3b.pdf", gstr_3b(**RIGHT))
    screen = files(browser, claim)
    assert screen["files"][-1]["kind"] == "GSTR-3B"
    # It's only compared, so 1A isn't filled again
    assert (screen["ready"], screen["claim"]["needs_filling"]) == (True, False)
    found = checks(screen)
    assert all(agrees for *_, agrees in found.values())
    assert [*found] == [OTHER, RC_ITC, RC_VALUE, RC_TAX, SALES_VALUE, SALES_TAX]
    assert found[RC_VALUE][:2] == (8000, 8000)
    assert [side["file"] for side in screen["with_3b"][0]["sides"]] == ["2B", "GSTR-1"]

    def both(shown):
        """What the file and 1A have in each line."""
        sides = shown["with_3b"][0]["sides"]
        return {one["name"]: (one["in_file"], one["in_1a"]) for s in sides for one in s["lines"]}

    # On Export they're beside each other, and 1A only once it has no errors
    before = both(summary(browser, claim))
    assert {in_1a for _, in_1a in before.values()} == {None}
    correct(browser, claim)
    shown = summary(browser, claim)
    after = both(shown)
    assert after.pop(REVERSED)[0] is None  # 2B can't tell it
    assert after == {name: (in_file, in_file) for name, (in_file, _) in before.items()}
    found = checks(shown)
    # 17(5) is known only now: BP/3 is blocked, and 3B hasn't reversed it
    [blocked] = [one for one in INVOICES if one.number == "BP/3"]
    assert found.pop(REVERSED) == (0, sum(taxes([blocked])), False)
    assert all(agrees for *_, agrees in found.values())
    assert set(shown["reversals"].values()) == {"0.00"}


def test_a_difference_is_shown_by_tax_and_stops_nothing(browser, claim):
    igst, cgst, sgst, cess = ITC
    browser.upload(
        claim, "3b.pdf", gstr_3b(**RIGHT | {"other_itc": (igst + 1, cgst + 50, sgst - 50, cess)})
    )
    fill(browser, claim)
    screen = files(browser, claim)
    assert screen["ready"]
    in_3b, ours, agrees = checks(screen)[OTHER]
    assert (round(in_3b - ours, 2), agrees) == (1, False)  # even if the total nearly agrees
    line = screen["with_3b"][0]["sides"][0]["lines"][0]
    assert [head["agrees"] for head in line["heads"]] == [True, False, False, True]


def test_itc_2b_does_not_allow_and_notes_reduced_less(browser, claim):
    bill = replace(SAMPLE.invoices[0], number="A/1", value=1000, cgst=90, sgst=90)
    two_b = samples.gstr_2b(
        [
            bill,
            replace(bill, number="A/2", itc="No"),
            replace(bill, number="A/3", itc="No", reverse_charge="Yes"),
            replace(bill, number="A/4", invoice_type="SEZ supplies with payment of tax"),
        ]
    )
    browser.upload(claim, "2b.xlsx", samples.to_bytes(two_b))
    browser.upload(claim, "3b.pdf", gstr_3b())
    found = {name: ours for name, (_, ours, _) in checks(files(browser, claim)).items()}
    # Tax is payable on A/3 even without its ITC, and 3B has the ITC of SEZ bills too
    assert found == {OTHER: 360, RC_ITC: 0, RC_VALUE: 1000, RC_TAX: 180}


def test_each_month_has_its_own(browser, claim):
    april = Month(2025, 4)
    bills = {
        "032025": [Sale(ASTER, "SF/1", "04-03-2025", (SANDAL_A,))],
        "042025": [
            Sale(ASTER, "SF/2", "04-04-2025", (SANDAL_A,)),
            Sale(BIRCH, "CN/1", "05-04-2025", (replace(SANDAL_A, amount=400),), kind=CREDIT),
        ],
    }
    for month, its in bills.items():
        small = [sales.small(500 if month == "032025" else 300, 12), sales.small(70, 0)]
        name = {"032025": ("March", "2024-25"), "042025": ("April", "2025-26")}[month]
        two_b = samples.gstr_2b([], period=name)
        browser.upload(claim, f"2b {month}.xlsx", samples.to_bytes(two_b))
        made = sales.gstr_1(its, small, month=month)
        browser.upload(claim, f"r1 {month}.json", sales.to_json(made))
    browser.upload(claim, "3b.pdf", gstr_3b(month=april, by_rules=(5, 0, 0, 0)))
    screen = files(browser, claim)
    assert [one["month"] for one in screen["with_3b"]] == ["April 2025"]
    assert checks(screen, "April 2025")[SALES_VALUE][1] == 1000 - 400 + 300
    browser.upload(claim, "3b march.pdf", gstr_3b(by_rules=(7, 0, 0, 0), others=(0, 2, 2, 0)))
    screen = files(browser, claim)
    assert checks(screen)[SALES_VALUE][1] == 1500


def test_what_is_wrong_with_a_3b(browser, claim):
    fill(browser, claim)

    def error(content):
        browser.upload(claim, "3b.pdf", content)
        file = files(browser, claim)["files"][-1]
        browser.ask("DELETE", f"{claim}/files/{file['id']}")
        return file["error"] and (file["error"]["name"], file["error"]["line"])

    other = samples.make_gstin("32", "Z", 9)
    assert error(gstr_3b()) is None
    assert error(gstr_3b(gstin=other))[0] == "Another GSTIN"
    assert error(gstr_3b(month=Month(2024, 11))) == (
        "Months not together", "Remove this 3B, and claim November 2024 separately",
    )  # fmt: skip
    assert error(gstr_3b(arn="")) == (
        "Not filed yet", "File this 3B on the portal, then upload it again",
    )  # fmt: skip
    browser.upload(claim, "first.pdf", gstr_3b())
    assert error(gstr_3b())[0] == "Uploaded twice"
    # With an error, it isn't compared
    assert len(files(browser, claim)["with_3b"]) == 1


def test_a_3b_uploaded_first(browser, claim):
    """It gives the month only until there's a 2B or a GSTR-1."""
    browser.upload(claim, "3b.pdf", gstr_3b())
    assert files(browser, claim)["claim"]["title"] == "March 2025"
    two_b = samples.gstr_2b([], period=("February", "2024-25"))
    browser.upload(claim, "2b.xlsx", samples.to_bytes(two_b))
    screen = files(browser, claim)
    assert screen["claim"]["title"] == "February 2025"
    assert screen["files"][0]["error"]["name"] == "Months not together"


def test_the_reversals_come_from_3b_if_every_month_has_one(browser, claim):
    fill(browser, claim)
    correct(browser, claim)
    assert summary(browser, claim)["reversals"] is None
    made = gstr_3b(**RIGHT, by_rules=(1, 2, 3, 4), others=(5, 6, 7, 8.5))
    browser.upload(claim, "3b.pdf", made)
    assert [*summary(browser, claim)["reversals"].values()] == [
        "1.00", "2.00", "3.00", "4.00", "5.00", "6.00", "7.00", "8.50",
    ]  # fmt: skip
