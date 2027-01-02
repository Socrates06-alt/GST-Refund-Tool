"""The outward side, used as a client would: its sheet, the switch, the items and the export."""

import re
from dataclasses import replace
from datetime import date

import pytest
from playwright.sync_api import expect

from tests.export import utility
from tests.samples import sales, workbooks
from tests.samples.gstr_3b import gstr_3b
from tests.samples.sales import ASTER, BIRCH, CASH, CREDIT, DEBIT, GLUE, SANDAL_A, Sale

NAMELESS = replace(SANDAL_A, name="SANDAL C", hsn="")
BELT = replace(SANDAL_A, name="BELT", hsn="", group="SUNDRY")

BILLS = [
    Sale(ASTER, "SF/1", "04-03-2025", (SANDAL_A,)),
    Sale(ASTER, "SF/2", "05-03-2025", (NAMELESS,)),
    Sale(BIRCH, "SF/3", "06-03-2025", (BELT,)),
    Sale(BIRCH, "SF/4", "07-03-2025", (SANDAL_A,)),
    Sale(ASTER, "CN/1", "08-03-2025", (SANDAL_A,), kind=CREDIT),
]
SMALL = [sales.small(1000, 12), sales.small(500, 18)]
BOOKS = [
    *BILLS[:3],
    replace(BILLS[3], lines=(replace(SANDAL_A, amount=900),)),
    Sale(CASH, "C/1", "05-03-2025", (SANDAL_A, GLUE)),
]
FILES = {
    "r1.json": sales.to_json(sales.gstr_1(BILLS, SMALL)),
    "sales.xlsx": workbooks.to_bytes(sales.sales_register(BOOKS)),
}
NO_INWARD = [workbooks.Invoice(workbooks.NORTHGATE, "NS/1", "04/03/2025", 1000, cgst=90, sgst=90)]


def suggestions(screen):
    """The button, which has their number beside its name."""
    return screen.page.locator("[data-tip=use-suggestions]")


@pytest.fixture
def outward(screen):
    screen.to_outward(
        two_b=workbooks.to_bytes(workbooks.gstr_2b(NO_INWARD)), register=None, outward=FILES
    )
    return screen


def test_suggestions_with_several_hsns(screen):
    """Where there are several, it's ticked once an HSN is picked. Every invoice can be seen."""
    bag = replace(SANDAL_A, name="BAG", hsn="4202")
    blank = [Sale(ASTER, f"SF/{n}", "05-03-2025", (NAMELESS,)) for n in range(2, 12)]
    sold = [Sale(ASTER, "SF/1", "04-03-2025", (SANDAL_A,)), *blank,
            Sale(BIRCH, "B/1", "06-03-2025", (SANDAL_A, replace(bag, group="BAGS")))]  # fmt: skip
    note = Sale(BIRCH, "DN/1", "08-03-2025", (SANDAL_A,), kind=DEBIT)
    files = {
        "r1.json": sales.to_json(sales.gstr_1([*sold, note])),
        "sales.xlsx": workbooks.to_bytes(sales.sales_register(sold)),
    }
    screen.to_outward(outward=files)
    suggestions(screen).click()
    lines = screen.page.locator("dialog .offer")
    item, several = lines.nth(0), lines.nth(1)
    expect(item).not_to_contain_text("SF/11")
    screen.button("Show all 10").click()
    expect(item).to_contain_text("SF/11")
    # Only the group with one HSN has a tick for all of it
    groups = screen.page.locator("dialog .why")
    expect(groups.get_by_role("checkbox")).to_have_count(1)
    # Its heading is beside that circle, and the others are in line with it
    circle = groups.get_by_role("checkbox").bounding_box()
    headings = [one.bounding_box()["x"] for one in groups.locator(".pill").all()]
    assert set(headings) == {circle["x"] + circle["width"] + 8}
    small = item.get_by_role("checkbox").bounding_box()
    name = item.get_by_text("SANDAL C").evaluate("""(cell) => {
        const range = document.createRange();
        range.selectNodeContents(cell);
        return range.getBoundingClientRect().x;
    }""")
    assert name == small["x"] + small["width"] + 8
    groups.get_by_role("checkbox").check()
    expect(item.get_by_role("checkbox")).to_be_checked()
    expect(several.get_by_role("checkbox")).to_be_disabled()
    expect(screen.page.locator("dialog").get_by_role("status")).to_have_text("Fills 10 rows")
    several.get_by_role("combobox").click()
    screen.page.get_by_role("option", name="4202").click()
    expect(several.get_by_role("checkbox")).to_be_checked()
    expect(screen.page.locator("dialog").get_by_role("status")).to_have_text("Fills 11 rows")
    screen.button("Fill").click()
    screen.page.get_by_text("Fill and save to the master").click()
    screen.message("HSN filled on 11 rows. Saved to the master")
    screen.errors(0)


def test_what_an_error_offers_is_in_its_cell_too(outward):
    screen = outward
    screen.page.get_by_role("button", name=re.compile("^Choices, HSN.SAC for .*SF.2$")).click()
    options = screen.page.get_by_role("option")
    expect(options).to_have_text(["Use 640299"])
    options.click()
    screen.message("Saved to the master")
    expect(screen.cell("SF/2", "HSN/SAC")).to_have_value("640299")
    expect(screen.page.get_by_role("button", name=re.compile("^Choices, .*SF.2$"))).to_have_count(0)
    cell = screen.cell("CN/1", "HSN/SAC")  # it can still be typed in, or opened with the arrow key
    cell.press("ArrowDown")
    expect(options).to_have_count(1)
    screen.page.keyboard.press("Escape")
    screen.type("CN/1", "HSN/SAC", "4203")
    expect(cell).to_have_value("4203")
    screen.errors(2)


def small_row(screen, place):
    return screen.page.locator("tbody tr").filter(has=screen.page.locator(".fixed")).nth(place)


def test_from_the_files_to_the_json(outward):
    screen = outward
    expect(screen.page.locator(".sheet th")).to_have_count(13)
    screen.errors(4)
    expect(screen.side("Inward")).to_have_text(re.compile("Inward 1$"))
    expect(screen.side("Outward")).to_have_text(re.compile("Outward 4$"))

    number = suggestions(screen).locator(".count").inner_text()
    suggestions(screen).click()
    expect(screen.page.locator("dialog h2")).to_have_text("Suggestions")
    expect(screen.page.locator("dialog .offer")).to_have_count(int(number))
    expect(screen.page.locator("dialog tbody tr")).to_have_text([
        "Use 640299",
        "SANDAL C6402991SF/2",
        "Use 640299",
        "Credit Note to Aster Footwear6402991CN/1",
    ])  # fmt: skip
    first, second = screen.page.locator("dialog .pill").all()
    why = screen.page.locator("dialog .pop")
    first.hover()
    expect(why).to_contain_text("The register has no HSN for SANDAL C.")
    expect(why).to_contain_text("Every other GENTS item at 12% has it.")
    expect(why).to_contain_text("Check it with the bill, and tick what's right.")
    second.click()
    expect(why).to_contain_text("GSTR-1 doesn't give the HSN of a note")
    expect(why).to_contain_text("It's the only HSN this buyer bought at 12%.")
    screen.page.keyboard.press("Escape")
    expect(why).to_have_count(0)
    expect(screen.page.locator("dialog h2")).to_be_visible()  # only the explanation closes
    use = screen.page.locator("dialog .offer").get_by_role("checkbox")
    expect(screen.button("Fill")).to_be_disabled()  # nothing is ticked at first
    use.nth(0).check()
    expect(screen.page.locator("dialog").get_by_role("status")).to_have_text("Fills 1 row")
    use.nth(1).check()
    expect(screen.page.locator("dialog").get_by_role("status")).to_have_text("Fills 2 rows")
    screen.button("Fill").click()
    screen.sees("this item gets its HSN from the master every month")
    screen.page.keyboard.press("Escape")
    expect(screen.page.get_by_text("Fill and save to the master")).to_have_count(0)
    expect(screen.page.locator("dialog .offer")).to_have_count(2)  # nothing is filled yet
    expect(screen.page.locator("dialog").get_by_role("status")).to_have_text("Fills 2 rows")
    screen.button("Fill").click()
    screen.page.get_by_text("Fill and save to the master").click()
    screen.message("HSN filled on 2 rows. Saved to the master")
    expect(screen.page.locator("dialog")).to_have_count(0)
    screen.errors(2)
    expect(suggestions(screen)).to_have_count(0)
    screen.button("Undo").click()
    screen.errors(4)
    screen.choose("SF/2", "Use 640299")
    screen.message("Saved to the master")
    screen.choose("CN/1", "Use 640299")
    screen.type("SF/3", "HSN/SAC", "4203")
    screen.choose("SF/4", "Use GSTR-1's amounts")
    screen.message("SF/4 equals GSTR-1")
    expect(screen.cell("SF/4", "Taxable Value")).to_have_value("1,000.00")
    screen.errors(0)

    screen.side("Inward").click()
    screen.errors(1)
    screen.type("NS/1", "HSN/SAC", "640620")
    screen.type("NS/1", "Category", "Inputs")
    screen.errors(0)
    screen.link("Export").click()
    screen.title("Export March 2025")
    for side in ("Inward", "Outward"):
        screen.unfold(side)
    inward = screen.page.get_by_label("Inward totals")
    totals = screen.page.get_by_label("Outward totals")
    expect(inward).to_contain_text("Total tax 180.00, eligible ITC 180.00")
    expect(totals).to_contain_text("Total tax 570.00")
    expect(totals.locator("tr.total")).to_contain_text("4,500.00")
    screen.unfold("Good to know")
    given = screen.fold("Good to know, Outward").get_by_role("button")
    given.filter(has_text="HSNs given by you").click()
    screen.sees("SANDAL C: 640299, 1 row")
    screen.button("No reversals").click()
    with screen.page.expect_download() as download:
        screen.button("Create JSON").click()
    statement = utility.read(download.value.path().read_bytes())
    assert utility.errors(statement, date(2025, 6, 15)) == []
    assert ["ohsn" in one for one in statement["stmt01A"]] == [False] + [True] * 6

    # The next claim has these items already
    screen.link("Sample Footwear Exports").click()
    screen.page.get_by_role("button", name=re.compile("^Master [0-9]+$")).click()
    screen.button("Outward 2").click()
    expect(screen.page.get_by_label("HSN/SAC, SANDAL C")).to_have_value("640299")


def test_each_side_stays_as_it_was_left(outward):
    screen = outward
    screen.button("Errors 4").click()
    screen.page.get_by_role("searchbox").fill("SF/2")
    expect(screen.page.locator("tbody tr")).to_have_count(1)
    screen.side("Inward").click()
    expect(screen.button("All 1")).to_have_attribute("aria-pressed", "true")
    expect(screen.page.get_by_role("searchbox")).to_have_value("")
    screen.page.go_back()
    expect(screen.page.get_by_label("1A outward rows")).to_be_visible()
    expect(screen.page.get_by_role("searchbox")).to_have_value("SF/2")
    expect(screen.page.locator("tbody tr")).to_have_count(1)
    screen.page.reload()
    expect(screen.side("Outward")).to_have_attribute("aria-pressed", "true")


def test_only_the_columns_to_correct(outward):
    outward.button("Errors 4").click()
    outward.button("Flagged").click()
    heads = outward.page.locator(".sheet th")
    bill = ["Sr. No.", "Status", "No.", "HSN/SAC", "Taxable Value"]
    expect(heads).to_have_text([*bill, "Tax Rate", "Central Tax", "State/UT Tax"])
    outward.choose("SF/4", "Use GSTR-1's amounts")
    expect(heads).to_have_text(bill)


def test_b2c_small(outward):
    """Its details can't be changed, and each row is left out alone."""
    screen, row = outward, small_row(outward, 1)
    expect(row.locator(".fixed")).to_have_text(
        ["B2C-Small", "Invoice/Bill of Entry", "B2COTH", "01-07-2017"]
    )
    expect(row.locator("input")).to_have_count(7)
    row.locator("button.pill").click()
    buttons = screen.page.locator(".picks button")
    expect(buttons).to_have_text(["Leave out this row"])
    buttons.click()
    expect(row.locator("button.pill")).to_have_text("Left out")
    expect(small_row(screen, 0).locator("button.pill")).to_have_text("Ready")
    row.locator("button.pill").click()
    buttons.filter(has_text="Bring back this row").click()
    expect(row.locator("button.pill")).to_have_text("Ready")


def test_adding_a_row(outward):
    screen, cell = outward, outward.page.get_by_label
    screen.cell("SF/1", "Taxable Value").click()
    screen.button("Add row").click()
    box = screen.box
    expect(box.get_by_label("No.", exact=True)).to_have_value("SF/1")
    expect(box.get_by_label("Type of Document", exact=True)).to_have_text("Invoice/Bill of Entry")
    expect(box.get_by_label("HSN/SAC", exact=True)).to_be_focused()  # the first blank one
    for name, typed in (("HSN/SAC", "4202"), ("Tax Rate", "12"), ("Taxable Value", "100")):
        cell(name, exact=True).fill(typed)
    cell("Taxable Value", exact=True).press("Tab")
    expect(cell("Central Tax", exact=True)).to_have_value("6.00")
    screen.button("Add").click()
    screen.message("Row added to SF/1")
    expect(screen.status("SF/1")).to_have_count(1)
    expect(screen.status("SF/1")).to_contain_text("Doesn't add up to GSTR-1")
    screen.choose("SF/1", "Remove this row", 1)
    expect(screen.status("SF/1")).to_have_text("Ready")
    screen.button("Add row").click()
    box.get_by_label("No.", exact=True).fill("SF/99")
    screen.button("Add").click()
    screen.sees("Not in GSTR-1")


def test_the_items(screen):
    screen.add_client()
    screen.button("Master 0").click()
    screen.button("Outward 0").click()
    screen.sees("No items yet")
    screen.button("Add row").click()
    screen.button("Add").click()
    expect(screen.box.locator(".error")).to_have_count(2)
    screen.sees("Type the item's name")
    cell = screen.page.get_by_label
    cell("Item", exact=True).fill("Sandal A")
    cell("HSN/SAC", exact=True).fill("640299")
    screen.button("Add").click()
    screen.message("Item added")
    cell("HSN/SAC, Sandal A").fill("64")
    cell("HSN/SAC, Sandal A").press("Enter")
    screen.button("HSN invalid").click()
    screen.sees("Type 4, 6 or 8 digits")
    screen.page.keyboard.press("Escape")
    cell("HSN/SAC, Sandal A").fill("6402")
    cell("HSN/SAC, Sandal A").press("Enter")
    screen.page.reload()
    screen.button("Master 1").click()
    screen.button("Outward 1").click()
    expect(cell("HSN/SAC, Sandal A")).to_have_value("6402")
    screen.button("Remove Sandal A").click()
    screen.sees("No items yet")


@pytest.mark.parametrize("new_user", [True])
def test_the_tour(screen):
    """What's only on this side is explained once it's there."""
    screen.page.evaluate("localStorage.setItem('tour', '{\"skipped\": true}')")
    screen.page.reload()
    screen.to_outward(outward=FILES)
    screen.button("What each button does").click()
    screen.tours("Inward and Outward", "Status", "All, Errors, Ready", "Filter", "Add row",
                 "Suggestions", "Recheck", "Undo", "Export")  # fmt: skip


THREE_B = {"sales": (4500, 0, 285, 285, 0), "by_rules": (0, 3, 3, 0), "others": (0, 0, 0, 7.5)}


def test_the_3b_check(outward):
    screen = outward
    screen.link("Files").click()
    screen.title("March 2025")
    opens = screen.button(re.compile("^3B check"))
    shown = screen.page.get_by_role("dialog", name="3B check")
    expect(opens).to_have_count(0)
    made = gstr_3b(**THREE_B, other_itc=(0, 590, 90, 0))
    screen.pick_file("Upload the 3B of March 2025", "3b.pdf", made)
    expect(opens).to_have_text("1 difference")
    opens.click()
    expect(shown.get_by_role("button", name=re.compile("^March"))).to_contain_text("1 difference")
    row = shown.get_by_role("row")
    expect(row.filter(has_text="ITC on all other purchases")).to_contain_text("500.00 more in 3B")
    expect(row.filter(has_text="Tax on sales")).to_contain_text("570.00570.00Agrees")
    screen.button("ITC on all other purchases 4(A)(5)").click()
    expect(row.filter(has_text="Central Tax")).to_contain_text("590.0090.00500.00 more in 3B")
    expect(row.filter(has_text="State/UT Tax")).to_contain_text("Agrees")

    shown.get_by_role("button", name="Close").click()
    expect(shown).to_have_count(0)

    # It doesn't stop the client, and nothing is filled again
    screen.button("Continue to review").click()
    screen.title("Review March 2025")
    screen.side("Outward").click()
    suggestions(screen).click()
    groups = screen.page.locator("dialog .why").get_by_role("checkbox")
    expect(groups).to_have_count(2)
    for group in groups.all():
        group.check()
    expect(screen.page.locator("dialog").get_by_role("status")).to_have_text("Fills 2 rows")
    screen.button("Fill").click()
    screen.page.get_by_text("Fill and save to the master").click()
    screen.errors(2)
    screen.type("SF/3", "HSN/SAC", "4203")
    screen.choose("SF/4", "Use GSTR-1's amounts")
    screen.errors(0)
    screen.side("Inward").click()
    screen.type("NS/1", "HSN/SAC", "640620")
    screen.type("NS/1", "Category", "Inputs")
    screen.errors(0)
    screen.link("Export").click()
    screen.title("Export March 2025")
    expect(screen.fold("3B check")).to_contain_text("2 differences")
    screen.unfold("3B check")
    expect(screen.fold("3B check")).to_contain_text("In 1A")
    reversed_ = screen.fold("3B check").get_by_role("row").filter(has_text="under section 17(5)")
    expect(reversed_).to_contain_text("6.00 more in 3B")
    expect(screen.fold("Reversals")).to_contain_text("Filled from 3B")
    screen.unfold("Reversals")
    for name in ("Inward", "Outward", "Good to know"):
        screen.unfold(name)
    expect(screen.button("No reversals")).to_have_count(0)
    expect(screen.page.get_by_label("Others, Cess")).to_have_value("7.50")
    with screen.page.expect_download() as download:
        screen.button("Create JSON").click()
    reversed_ = utility.read(download.value.path().read_bytes())["rvslData"]
    assert (reversed_["rvslCGST"]["tolCGST"], reversed_["rvslOthr"]["tolCess"]) == ("3.00", "7.50")
    # Its rows can't be changed now, but each step still opens
    screen.step("Review").click()
    screen.sees("Already exported")
    screen.button("What each button does").click()
    screen.step("Files").click()
    screen.title("March 2025")
    screen.step("Export").click()
    expect(screen.button("Download again")).to_be_visible()
