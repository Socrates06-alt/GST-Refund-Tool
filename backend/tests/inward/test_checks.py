"""Every error and note: what causes it, what just avoids it, and exactly how it reads."""

import re
from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest

from app.core.explain import explain
from app.core.source import Source
from app.inward.review.check_invoice import Other, check_invoice
from app.inward.review.sheet import SheetRow
from app.lists.blocked_credit import BlockedAnswer
from app.review.marks import Choice, Option
from app.setup.wording import BLOCKED_OR_NOT
from tests.inward.common import (
    CREDIT,
    DAY,
    DEBIT,
    SOLES,
    context,
    errors,
    invoice,
    item,
    marks,
    master,
    sheet,
    type_amounts,
)
from tests.samples.workbooks import CLIENT

CARS = master(("8703", "Capital Goods"))
TWO = item(value=20000), item(value=30000, hsn="6402")


def with_details(**changes):
    made = sheet(invoice())
    for name, value in changes.items():
        setattr(made, name, value)
    return made


def with_row(*items, two_b=None, using=SOLES, answers=None, **changes):
    """The first row is changed."""
    made = sheet(two_b or invoice(), *items, using=using, answers=answers)
    for name, value in changes.items():
        setattr(made.rows[0], name, value)
    return made


def typed_rate(rate):
    made = with_row(rate=D(rate))
    made.rows[0].sources["rate"] = Source.TYPED
    return made


def note(**more):
    return invoice(value=10000, tax=1800, type=CREDIT, **more)


def with_amounts(value, half, **more):
    """One row, with the amounts typed from the bill."""
    made = sheet(more.pop("two_b", None) or invoice(), **more)
    type_amounts(made, value, half)
    return made


def split_again():
    """A second row with the same HSN, rate and category, as if joining them had failed."""
    made = sheet(invoice(), *TWO)
    made.rows[1].hsn = made.rows[0].hsn
    made.rows[1].category = made.rows[0].category
    return made


SECTION = "### What the client reads"
SUPPLY = "Pick Registered Persons if the bill has GST on it, or Reverse Charge if it doesn't"
MIXED = (
    "Check the bill. If it has two rates and the same total as 2B, click Split by rates. "
    "If it has more, click Add row and enter each one. If it has only one rate, type it"
)
GOODS = "Pick Inputs, or Capital Goods if it's a machine or other asset"
SEVERAL_ROWS = (
    "Correct the amounts from the bill, or add the item that's missing. "
    "If this item isn't on the bill, click Remove this row. "
    "If the rows are the same as the bill, click 2B is wrong, use the bill's"
)

# Name, line, cell, what causes it, and what just avoids it
ERRORS = [
    ("Supply type missing", SUPPLY, "supply_type",
     sheet(invoice(reverse_charge=None)), sheet(invoice(reverse_charge=True))),
    ("GSTIN missing", "Type the supplier's GSTIN", "gstin", with_details(gstin=""), None),
    ("GSTIN invalid", "Correct it from the bill", "gstin",
     with_details(gstin="32AAAAA0001A1ZB"), with_details(gstin="32AAAAA0001A1ZA")),
    ("Client's own GSTIN", "Type the supplier's GSTIN instead", "gstin",
     with_details(gstin=CLIENT), None),
    ("Name missing", "Type the supplier's name", "name", with_details(name=""), None),
    ("Name too long", "Use up to 100 characters", "name",
     with_details(name="A" * 101), with_details(name="A" * 100)),
    ("Document type missing", "Pick invoice, credit note or debit note", "document_type",
     sheet(invoice(type=None)), None),
    ("Number missing", "Type it from the bill", "number",
     with_details(number="0/0"), with_details(number="0/1")),
    ("Number too long", "Use up to 16 characters", "number",
     with_details(number="1" * 17), with_details(number="1" * 16)),
    ("Symbol in the number", "Use only letters, digits, / and -", "number",
     with_details(number="A_1"), with_details(number="A-1")),
    ("Date missing", "Type it from the bill, as dd-mm-yyyy", "date", with_details(date=None), None),
    ("Date invalid", "Type it from the bill, as dd-mm-yyyy", "date",
     with_details(date=None, unreadable={"date": "31-02-2025"}), None),
    ("Date before GST", "Correct the date from the bill, or leave the invoice out", "date",
     with_details(date=date(2017, 6, 30)), with_details(date=date(2017, 7, 1))),
    ("Date in the future", "Correct it from the bill", "date",
     with_details(date=date(2025, 6, 16)), None),
    ("Date after the claim", "Correct the date from the bill, or leave the invoice out", "date",
     with_details(date=date(2025, 4, 1)), with_details(date=date(2025, 3, 31))),
    ("HSN missing", "Type it from the bill", "hsn", sheet(invoice(), using=master()), None),
    ("HSN invalid", "Type 4, 6 or 8 digits", "hsn", with_row(hsn="64062"), with_row(hsn="6406")),
    ("Rate missing", "Type it from the bill", "rate", with_row(rate=None), None),
    ("Tax Rate invalid", "Type numbers only", "rate",
     with_row(rate=None, unreadable={"rate": "x"}), None),
    ("CGST % and SGST % differ", "Type the total of both from the bill, such as 18", "rate",
     sheet(invoice(), item(cgst_rate=D(9), sgst_rate=D(6))),
     sheet(invoice(), item(cgst_rate=D(9), sgst_rate=D(9)))),
    ("Unusual rate 14.75%", MIXED, "rate",
     sheet(invoice(tax=7375)), typed_rate(18)),
    ("Category missing", GOODS, "category", with_row(category=""), None),
    ("Wrong category", GOODS, "category",
     with_row(category="Input Services"), with_row(category="Capital Goods")),
    ("Wrong category", "Pick Input Services", "category",
     with_row(hsn="996511"), with_row(hsn="996511", category="Input Services")),
    ("Inputs or Capital Goods?", "Pick the right one",
     "category",
     sheet(invoice(), item(group="Fixed Asset")), sheet(invoice(), item(group="Fixed"))),
    ("Value missing", "Type it from the bill", "value", with_row(value=None), None),
    ("Tax is more than value", "Correct them from the bill", "value",
     sheet(invoice(value=100, tax=D("100.02"))), sheet(invoice(value=100, tax=100))),
    ("Tax missing", "Type the tax from the bill, or leave the invoice out", "igst",
     sheet(invoice(tax=0)), None),
    ("Tax missing", "Type the tax from the bill, or leave the invoice out", "sgst",
     with_row(sgst=None), None),
    ("Tax missing", "Type the tax from the bill, or leave the invoice out", "cgst",
     with_row(cgst=None), None),
    ("Tax missing", "Leave the invoice out", "igst",
     sheet(invoice(tax=0, reverse_charge=True)), sheet(invoice(reverse_charge=True))),
    ("IGST with CGST or SGST", "Remove the one that isn't on the bill", "igst",
     with_row(igst=D(1)), sheet(invoice(tax=0, igst=9000))),
    ("CGST and SGST differ", "Correct them from the bill, or leave the invoice out", "cgst",
     sheet(invoice(cgst=D(4500), sgst=D("4501.01"))),
     sheet(invoice(cgst=D(4500), sgst=D(4501)))),
    ("Tax doesn't match rate", "Correct the rate, the value or the tax from the bill", "cgst",
     typed_rate(12), typed_rate(18)),
    ("Cess missing",
     "Type it on the row of the item that has cess. "
     "If the bill has no cess, click 2B is wrong, use the bill's", "cess",
     sheet(invoice(cess=500), *TWO), sheet(invoice(cess=500), item())),
    ("Taxable Value invalid", "Type numbers only", "value",
     with_row(value=None, unreadable={"value": "abc"}), None),
    ("Amount too long", "Correct it from the bill", "value",
     with_row(value=D(10**15)), with_row(value=D(10**15 - 1))),
    ("Minus amount", "Type it without the minus sign", "value", sheet(invoice(value=-1)), None),
    ("Total tax is wrong", "Type 9,000.00", "total_tax",
     with_row(total_tax=D("9000.01"), eligible_itc=D(1)), with_row(total_tax=D(9000))),
    ("17(5) not answered", BLOCKED_OR_NOT, "blocked",
     sheet(invoice(), item(hsn="8703"), using=CARS),
     sheet(invoice(), item(hsn="8703"), using=CARS, answers={"8703": BlockedAnswer.NO})),
    ("Eligible for ITC missing", "Pick Yes, No or Partially", "eligible",
     with_row(eligible=""), None),
    ("ITC availability unclear", "Pick Yes if this ITC can be claimed, or No if it can't",
     "eligible",
     sheet(invoice(itc_available=None)),
     with_row(two_b=invoice(itc_available=None), eligible="No", eligible_itc=D(0))),
    ("Eligible for ITC is wrong", "Pick Yes", "eligible",
     with_row(eligible="No", eligible_itc=D(0)), None),
    ("Eligible for ITC is wrong", "Pick No", "eligible",
     with_row(two_b=invoice(itc_available=False), eligible="Yes"),
     sheet(invoice(itc_available=False))),
    ("Eligible for ITC is wrong", "Pick No", "eligible",
     with_row(two_b=note(itc_to_be_reduced=False), eligible="Yes"),
     sheet(note(itc_to_be_reduced=False))),
    ("Eligible for ITC is wrong", "Pick Partially",
     "eligible", with_row(two_b=note(declared_reduction=D(1000)), eligible="Yes"),
     sheet(note(declared_reduction=D(1000)))),
    ("Eligible ITC missing", "Type the amount that can be claimed", "eligible_itc",
     with_row(blocked="Partially", eligible="Partially", eligible_itc=None),
     with_row(blocked="Partially", eligible="Partially", eligible_itc=D(0))),
    ("Eligible ITC too high", "Type 9,000.00 or less", "eligible_itc",
     with_row(eligible_itc=D("9000.01")), with_row(eligible_itc=D(9000))),
    ("Eligible ITC too high", "Type 0", "eligible_itc",
     with_row(blocked="Yes", eligible="No", eligible_itc=D("0.01")),
     with_row(blocked="Yes", eligible="No", eligible_itc=D(0))),
    ("2B period invalid", "Type it as mm-yyyy, such as 03-2025", "return_period",
     with_details(return_period="13-2025"), with_details(return_period="02-2025")),
    ("Entered more than once?", "Check the bill, and pick the HSN on it", "hsn",
     sheet(invoice(), item(), item(hsn="6402")), sheet(invoice(), item(), item())),
    ("Entered more than once?",
     "Check the bill. If it was entered more than once, click Yes, use 2B's amounts. "
     "If not, correct the rows", "value",
     sheet(invoice(), item(value=40000), item(value=60000, hsn="6402")),
     sheet(invoice(), *TWO)),
    ("Doesn't add up to 2B", SEVERAL_ROWS, "value",
     sheet(invoice(value=50200, tax=9036), *TWO), sheet(invoice(value=50001, tax=9000), *TWO)),
    ("Doesn't add up to 2B",
     "Check the bill. If it has the amounts here, click 2B is wrong, use the bill's. "
     "If an item is missing, add it. If 2B is right, click Use 2B's amounts",
     "value", with_amounts(45000, 4050), with_amounts(49999, 4500)),
    ("More than 2B",
     "Correct it from the bill. If the bill has more too, click Use 2B's amounts, "
     "and ask the supplier to correct their GSTR-1",
     "value", with_amounts(55000, 4950), with_amounts(50001, 4500)),
    ("More than 2B",
     "Correct the amounts from the bill. If this item isn't on the bill, click Remove this row. "
     "If the bill has more too, reduce the rows to 2B's amounts, "
     "and ask the supplier to correct their GSTR-1",
     "value", sheet(invoice(value=49800, tax=8964), *TWO),
     sheet(invoice(value=49999, tax=9000), *TWO)),
    ("More than 2B", "Click Use 2B's amounts, or leave the invoice out", "value",
     sheet(invoice(), item(value=70000)), sheet(invoice(), item(value=49999))),
    ("Less than 2B", "Correct it from the bill, or click Use 2B's amounts", "value",
     with_amounts(8000, 720, two_b=note()), with_amounts(12000, 1080, two_b=note())),
    ("Doesn't add up to 2B", 
     "Check the bill. If 2B is right, click Use 2B's amounts. "
     "If the bill has the register's amounts, type them in this row",
     "value", sheet(invoice(), item(value=30000)), sheet(invoice(), item(value=50001))),
    ("Duplicate row", "Add this row's amounts to that one, then remove this row", "hsn",
     split_again(), None),
]  # fmt: skip


def docs_rows():
    """Each row of "What the client reads" in tool_order.md, by its name."""
    text = (Path(__file__).parents[3] / "tool_order.md").read_text("utf-8")
    rows = [
        line.strip("| ").split(" | ")
        for line in text.split(SECTION)[1].split("\n### ")[0].splitlines()
    ]
    rows = [no_figures(" | ".join(row)) for row in rows if len(row) == 3]
    return {re.split(" [|] |, with", row)[0]: row for row in rows}


def no_figures(text):
    """Figures in the docs are examples."""
    return re.sub(r"\d[\d,.]*\d|\d|{row}", "#", text)


def in_the_docs(name, *texts):
    if name in ("Taxable Value invalid", "Tax Rate invalid"):
        name = "Amount invalid"
    row = docs_rows()[no_figures(name)]
    return all(no_figures(text) in row for text in texts)


@pytest.mark.parametrize(
    ("name", "line", "cell", "cause", "avoid"),
    [pytest.param(*case, id=f"{case[0]}, {case[2]}") for case in ERRORS],
)
def test_error(name, line, cell, cause, avoid):
    using = CARS if cause.rows[0].hsn == "8703" else SOLES
    if cause.rows[0].hsn == "" and name == "HSN missing":
        using = master()
    found = {(m.name, m.line, m.field) for m in marks(cause, using=using)[0].errors}
    assert (name, line, cell) in found
    whys = [mark.why for mark in marks(cause, using=using)[0].errors if mark.name == name]
    assert in_the_docs(name, *(why or explain(name) for why in whys), line)
    # A filled invoice with nothing wrong is the usual way to avoid it
    assert name not in errors(avoid or sheet(invoice(), item()), using=using)


def test_a_good_invoice_is_ready():
    for good in (sheet(invoice(), item()), sheet(invoice()), sheet(note()), sheet(invoice(), *TWO)):
        using = master(("640620", "Inputs"), ("6402", "Inputs"))
        for row in good.rows:
            row.category = "Inputs"
        assert all(not found.errors and not found.notes for found in marks(good, using=using))


def test_one_in_the_master():
    """It's offered, and says where it comes from, as the item may be another one."""
    [mark] = marks(with_row(hsn="", category=""))[0].errors
    assert (mark.name, mark.options) == ("HSN missing", (Option("640620", "Inputs"),))
    assert mark.why == (
        "The tool couldn't get this item's HSN from the register. The master has only 640620 "
        "for this supplier, and it may be for another item."
    )
    assert mark.line == "If the bill has 640620, click it. If not, type the one on the bill"
    assert in_the_docs("HSN missing", mark.why, mark.line)


def test_several_in_the_master():
    several = master(("640620", "Inputs"), ("6402", "Capital Goods"))
    [mark] = marks(sheet(invoice(), using=several), using=several)[0].errors
    assert (mark.name, mark.line) == (
        "Choose the HSN",
        "Pick the one on the bill, or type another",
    )
    assert mark.options == (Option("6402", "Capital Goods"), Option("640620", "Inputs"))


# --- Between invoices ---------------------------------------------------------------------


@pytest.mark.parametrize(
    ("other", "name", "line"),
    [
        (Other("Invoice/Bill of Entry", DAY, 7), "Same invoice twice",
         "is also in row {row}. It can be claimed only once."),
        (Other("Invoice/Bill of Entry", DAY, 7, "February 2025"), "Same invoice twice",
         "is also in the February 2025 claim. It can be claimed only once."),
        (Other("Invoice/Bill of Entry", date(2025, 4, 1), 7), None, ""),
        (Other("Invoice/Bill of Entry", date(2024, 4, 1), 7), "Same invoice twice", None),
        (Other(CREDIT, DAY, 7), None, ""),
    ],
)  # fmt: skip
def test_same_invoice_twice(other, name, line):
    found = marks(sheet(invoice(), item()), other)[0].errors
    assert [mark.name for mark in found] == ([name] if name else [])
    if line:
        assert found[0].why.endswith(line)
        assert in_the_docs(name, found[0].why, found[0].line)
        assert found[0].other_row == (None if other.claim else 7)


def test_same_note_number():
    [mark] = marks(sheet(note()), Other(DEBIT, DAY, 7))[0].errors
    assert (mark.name, mark.line, mark.other_row) == (
        "Same note number",
        "Correct the number that's wrong, or leave one of them out",
        7,
    )


# --- Notes --------------------------------------------------------------------------------


def only_note(made, row=0):
    [found] = marks(made)[row].notes
    assert in_the_docs(found.name, found.why.split(", and was changed")[0], found.line)
    return found.name, found.why, found.field, found.choices


def test_close_match():
    made = sheet(invoice(), item("B/9"))
    why = (
        "2B has this invoice as A/1. The register has B/9 from the same supplier, with the same "
        "date and amounts, so the tool took them as the same bill."
    )
    assert only_note(made) == ("Close match", why, "hsn", (Choice.REMOVE_MATCH,))
    assert marks(sheet(invoice("SF/7"), item("SF-7")))[0].notes == []


def test_repeat_removed():
    why = (
        "The register has invoice A/1 from this supplier 2 times, with the same items each time. "
        "They add up to 1,00,000.00, and 2B has 50,000.00, so the tool used it once."
    )
    assert only_note(sheet(invoice(), item(), item())) == ("Repeat removed", why, "value", ())
    [note] = marks(sheet(invoice(), item(), item(), item()))[0].notes
    assert note.line == "Nothing to do here. Remove the extra entries from your books"
    assert errors(sheet(invoice(), item(), item())) == []


def test_2b_rate_used():
    made = sheet(invoice(), item(value=20000, rate=5), item(value=30000, hsn="6402"))
    why = (
        "The tax is different in the register and in 2B. The register has 6,400.00, with items at "
        "5% and 18%. 2B has 9,000.00, which is 18% on everything. 1A must match 2B, so the tool "
        "put 18% on every item."
    )
    assert only_note(made) == ("2B's rate used", why, "rate", ())
    # One wrong rate is only in the export summary. A typed rate clears the note on its row
    assert marks(sheet(invoice(), item(rate=5)))[0].notes == []
    made.rows[0].sources["rate"] = Source.TYPED
    assert [len(found.notes) for found in marks(made)] == [0, 1]


def test_changed_from_2b():
    put_back = (Choice.PUT_BACK_DETAILS,)
    made = with_details(date=date(2025, 3, 5))
    why = "Date is 04-03-2025 in 2B, and was changed here to 05-03-2025."
    assert only_note(made) == ("Changed from 2B", why, "date", put_back)
    made = with_details(number="A/2", port_code="X")
    assert only_note(made)[1].endswith("changed here to A/2. 1 more detail was changed too.")
    why = "Port Code is blank in 2B, and was changed here to X."
    assert only_note(with_details(port_code="X"))[1] == why


def test_an_unusual_rate_says_if_it_is_not_in_the_register():
    rest = (
        "is 14.75% of its value. There was no such GST rate on the invoice's date. "
        "The bill may have items at different rates, or an amount in it may be wrong."
    )
    missing = "This invoice isn't in the purchase register, so the tool has only 2B's total. "

    def why(made):
        return marks(made)[0].errors[0].why

    made = sheet(invoice(tax=7375))
    assert why(made) == f"{missing}The tax {rest}"
    made.match_removed = True  # the client said that entry is another invoice
    assert why(made) == f"The tax on this invoice {rest}"
    # A note isn't matched if its amounts differ, so it may be there
    assert why(sheet(invoice(value=10000, tax=1475, type=CREDIT))).startswith("The tax on this")
    in_register = sheet(invoice(tax=7375), item())
    in_register.rows[0].rate = D("14.75")
    in_register.rows[0].sources["rate"] = Source.CALCULATED
    assert missing not in " ".join(one.why for one in marks(in_register)[0].errors)


# --- One error waits for another ----------------------------------------------------------


@pytest.mark.parametrize(
    ("made", "expected"),
    [
        # HSN blank: no category or 17(5) yet
        (sheet(invoice(), using=master()), ["HSN missing"]),
        (with_row(hsn="1", category="", blocked=""), ["HSN invalid"]),
        # Rate blank or unusual: the tax isn't checked against it yet
        (with_row(rate=None), ["Rate missing"]),
        (with_row(rate=D(13)), ["Unusual rate 13%"]),
        # No tax: there's no rate to find
        (sheet(invoice(tax=0)), ["Tax missing"]),
        (with_row(blocked="", eligible="", eligible_itc=None), ["17(5) not answered"]),
        (with_details(gstin="", number=""), ["GSTIN missing", "Number missing"]),
    ],
)
def test_waiting(made, expected):
    using = master() if expected == ["HSN missing"] else SOLES
    assert errors(made, using=using) == expected


def test_errors_come_in_the_order_of_the_columns():
    made = with_row(category="", value=None, hsn="6406", rate=None)
    made.gstin = ""
    assert errors(made)[:4] == [
        "GSTIN missing",
        "Rate missing",
        "Category missing",
        "Value missing",
    ]


# --- The rest -----------------------------------------------------------------------------


def test_left_out_is_not_checked():
    made = with_details(gstin="", left_out=True)
    assert errors(made) == []


def test_not_in_2b_hides_the_rest():
    made = with_details(document=None)
    [mark] = marks(made)[0].errors
    line = "Correct the GSTIN and number, or remove the row"
    assert (mark.name, mark.line) == ("Not in 2B", line)
    made.number = ""
    assert errors(made) == ["Number missing"]


def test_a_typed_rate_is_accepted_if_it_gives_the_tax():
    made = sheet(invoice(tax=7375))
    assert marks(made)[0].errors[0].choices == (Choice.SPLIT, Choice.ADD_ROW)
    made.rows[0].sources["rate"] = Source.TYPED
    assert errors(made) == []


def test_wrong_amounts_in_2b_can_be_corrected():
    made = sheet(invoice(cgst=D(4500), sgst=D(4000)), item())
    assert errors(made) == ["CGST and SGST differ"]
    made.rows[0].sgst = D(4500)
    made.rows[0].total_tax = made.rows[0].eligible_itc = D(9000)
    assert errors(made) == []


def test_wrong_head():
    made = sheet(invoice(), item())
    row = made.rows[0]
    row.igst, row.cgst, row.sgst = D(9000), None, None
    [mark] = marks(made)[0].errors
    assert mark.why.endswith("the same value and tax as 2B, but 2B has the tax as CGST and SGST.")


def test_a_missing_rate_on_a_split_row_comes_before_its_tax():
    made = sheet(invoice(), item())
    made.rows.append(SheetRow(id=2, added=True, hsn="6402", category="Inputs", value=D(5),
                              blocked="No", eligible="Yes", eligible_itc=D(0)))  # fmt: skip
    assert errors(made, row=1) == ["Rate missing", "More than 2B"]


def test_nothing_blank_is_ever_ready():
    """Every needed cell of a good row, cleared one at a time."""
    needed = (
        "hsn",
        "rate",
        "category",
        "value",
        "total_tax",
        "blocked",
        "eligible",
        "eligible_itc",
    )
    for name in needed:
        made = sheet(invoice(), item())
        setattr(made.rows[0], name, "" if isinstance(getattr(made.rows[0], name), str) else None)
        assert errors(made), name
    for name in ("supply_type", "gstin", "name", "document_type", "number", "return_period"):
        assert errors(with_details(**{name: ""})), name


# --- The rule files -----------------------------------------------------------------------


def test_every_name_is_in_the_rule_files():
    """Every name in tool_order.md is tested here, and every name tested is in tool_order.md."""
    tested = {no_figures(case[0]) for case in ERRORS} - {
        "Taxable Value invalid",
        "Tax Rate invalid",
    }
    tested |= {"Choose the HSN", "Not in #B", "Same invoice twice", "Same note number"}
    tested |= {
        "Close match",
        "Repeat removed",
        "#B's rate used",
        "Changed from #B",
        "Bill's amounts used",
        "Amount invalid",
    }
    assert docs_rows().keys() - {"Name", "Note", "---"} == tested


def test_check_gives_one_result_for_each_row():
    made = sheet(invoice(), *TWO)
    assert len(check_invoice(made, [], context())) == 2
