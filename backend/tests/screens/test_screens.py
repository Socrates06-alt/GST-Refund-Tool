"""Each screen, used as a client would."""

import json
import re
from dataclasses import replace
from datetime import date, timedelta

import pytest
from playwright.sync_api import expect

from tests.export import utility
from tests.inward.review import SAMPLE
from tests.samples import workbooks as samples
from tests.web.test_full_claim import MASTER, OUTWARD, REGISTER, TWO_B

GSTR_1 = next(content for name, content in OUTWARD.items() if name.endswith(".json"))


def test_a_full_claim(screen):
    screen.to_review()
    screen.errors(5)
    screen.link("Export").click()
    screen.title("Export March 2025")
    expect(screen.button("Create JSON")).to_be_disabled()
    expect(screen.fold("Outward")).to_contain_text("Equals GSTR-1")
    screen.page.get_by_label("Others, Cess").fill("9")
    screen.link("Inward Correct 5 rows").click()
    screen.title("Review March 2025")
    expect(screen.page.locator(".sheet tbody tr")).to_have_count(5)  # only those with an error
    screen.page.get_by_role("group", name="Show rows").get_by_role("button", name="All").click()

    screen.type("HF-118", "HSN/SAC", "996511")
    screen.errors(4)
    screen.type("BP/1", "HSN/SAC", "4819")
    screen.type("BP/1", "Category", "Inputs")
    screen.message("Saved to the master")
    screen.type("BP/CN/4", "HSN/SAC", "4819")
    screen.errors(2)  # its category came from the master
    screen.type("BP/2", "HSN/SAC", "4819")
    screen.type("BP/2", "Tax Rate", "15%")
    screen.errors(1)
    screen.type("BP/3", "HSN/SAC", "8703")
    screen.type("BP/3", "Category", "Capital Goods")
    screen.type("BP/3", "ITC Not Available u/s 17(5)", "Yes")
    screen.errors(0)
    screen.link("Export").click()

    screen.title("Export March 2025")
    screen.sees("Equals 2B")
    screen.sees("Equals GSTR-1")
    expect(screen.page.get_by_label("Others, Cess")).to_have_value("9")  # as typed before
    screen.button("What each button does").click()
    screen.tours("Totals", "Good to know", "Reversals", "No reversals", "Create JSON")
    screen.button("Create JSON").click()
    screen.sees("Type all eight amounts, or click No reversals")
    screen.button("No reversals").click()
    screen.page.get_by_label("Others, Cess").fill("150.5")
    with screen.page.expect_download() as download:
        screen.button("Create JSON").click()
    assert download.value.suggested_filename == f"1A_{samples.CLIENT}_032025.json"
    statement = utility.read(download.value.path().read_bytes())
    assert utility.errors(statement, date(2025, 6, 15)) == []
    assert statement["rvslData"]["rvslOthr"]["tolCess"] == "150.50"
    screen.sees("JSON created. The claim is now Exported")

    screen.link("Done").click()
    screen.button("Mark as filed").click()
    screen.message("Marked as filed")
    screen.link("Open March 2025").click()
    screen.sees("The claim is now Filed")
    screen.link("Clients").click()
    screen.sees("Filed")


def test_adding_a_client(screen):
    screen.sees("No clients yet")
    screen.button("Add client").click()
    expect(screen.page.get_by_label("GST name")).to_be_focused()
    expect(screen.box.locator(".error")).to_have_count(0)
    screen.button("Close").click()
    expect(screen.box).to_have_count(0)
    screen.button("Add client").click()
    screen.button("Add").click()
    screen.sees("Type the GST name")
    screen.sees("Type all 15 characters")
    screen.page.get_by_label("GST name").fill("Maple Bag Makers")
    screen.page.get_by_label("GSTIN", exact=True).fill(samples.OTHER_CLIENT)
    screen.button("Add").click()
    screen.message("Maple Bag Makers added")
    screen.page.get_by_role("searchbox").fill("shoe")
    screen.sees("No match")
    screen.page.get_by_role("searchbox").fill("")
    screen.button("Remove Maple Bag Makers").click()
    screen.page.locator(".pop").get_by_text("Remove client and all data").click()
    screen.message("Maple Bag Makers removed")
    screen.sees("No clients yet")


def test_the_master(screen):
    screen.add_client()
    screen.button("Master 0").click()
    screen.pick_file("Upload master", "m.xlsx", samples.to_bytes(samples.master([])))
    screen.message("No rows in this file. Fill in its suppliers, then upload it again")
    screen.pick_file("Upload master", "m.xlsx", MASTER)
    expect(screen.button("Inward 3")).to_be_visible()
    expect(screen.button("Master 3")).to_be_visible()
    screen.pick_file("Upload master", "m.xlsx", b"not Excel")
    screen.message("Can't read. Upload an Excel file without a password")

    screen.button("Add row").click()
    cell = screen.page.get_by_label
    expect(cell("Supplier GSTIN", exact=True)).to_be_focused()
    cell("Supplier GSTIN", exact=True).fill(samples.BLUEFERN[1])
    cell("HSN", exact=True).fill("48 19")
    expect(screen.box.locator(".error")).to_have_count(0)  # nothing is wrong until Add
    screen.button("Add").click()
    expect(screen.box.locator(".error")).to_have_count(1)
    screen.box.get_by_text("Category missing").click()
    screen.pick(cell("Category", exact=True), "Inputs")
    screen.button("Add").click()
    screen.message("Row added to the master")
    expect(screen.box).to_have_count(0)
    expect(cell("HSN, row 1")).to_have_value("4819")
    expect(screen.button("Master 4")).to_be_visible()

    screen.pick(cell("Category, row 1"), "Input Services")
    screen.button("Wrong category").hover()
    screen.sees("The category here is Input Services, but this HSN is for goods, not a service")
    screen.page.mouse.move(700, 20)
    expect(screen.page.locator(".pop")).to_have_count(0)
    screen.button("Wrong category").click()
    screen.sees("Pick Inputs, or Capital Goods if it's a machine or other asset")
    screen.page.locator(".pop button").click()
    expect(cell("Category, row 1")).to_be_focused()
    screen.pick(cell("Category, row 1"), "Inputs")
    expect(screen.page.locator("tbody .pill.red")).to_have_count(0)
    screen.button("Remove row 1").click()
    expect(screen.button("Master 3")).to_be_visible()


def test_the_17_5_list(screen):
    screen.add_client()
    screen.button("17(5) list 0").click()
    screen.button("Add row").click()
    cell = screen.page.get_by_label
    cell("HSN/SAC", exact=True).fill("87")
    screen.button("Add").click()
    expect(screen.box.locator(".error")).to_have_text(
        [
            "HSN invalid. Type 4, 6 or 8 digits",
            "Answer missing. Pick Yes if this ITC can't be claimed, No if it can, "
            "or Partially if only some of it can",
        ]
    )
    screen.pick(cell("17(5) answer", exact=True), "Yes")
    cell("HSN/SAC", exact=True).fill("8703")
    cell("HSN/SAC", exact=True).press("Enter")  # the same as Add
    screen.message("Answer added")
    screen.sees("Added by you")
    cell("HSN/SAC, 8703").fill("87")
    cell("HSN/SAC, 8703").press("Enter")
    screen.button("HSN invalid").click()
    screen.sees("Type 4, 6 or 8 digits")
    screen.page.keyboard.press("Escape")
    cell("HSN/SAC, 87").fill("8703")
    cell("HSN/SAC, 87").press("Enter")
    screen.pick(cell("17(5) answer, 8703"), "Partially")
    screen.page.reload()
    screen.button("17(5) list 1").click()
    expect(cell("17(5) answer, 8703")).to_have_text("Partially")
    screen.button("Remove 8703").click()
    screen.sees("No answers yet")


def test_earlier_claims_and_months(screen):
    screen.add_client()
    screen.button("Add earlier claim").click()
    screen.pick_month(screen.page.get_by_label("From month"), "February 2025")
    screen.pick_month(screen.page.get_by_label("To month"), "January 2025")
    expect(screen.box.locator(".error")).to_have_count(0)
    screen.button("Add").click()
    screen.sees("The first month must come before the last")
    screen.pick_month(screen.page.get_by_label("From month"), "December 2024")
    screen.button("Add").click()
    screen.message("Earlier claim added")
    screen.sees("Claimed earlier")
    screen.pick_month(screen.page.get_by_label("From month"), "February 2025")
    screen.button("Months are reversed").click()
    screen.sees("The first month must come before the last")
    screen.page.keyboard.press("Escape")
    screen.pick_month(screen.page.get_by_label("From month"), "December 2024")
    screen.message("Earlier claim saved")

    screen.start_claim()
    expect(screen.page.get_by_label("From month")).to_have_text("February 2025")
    expect(screen.button("Continue to review")).to_be_disabled()
    screen.pick_file("Upload files", "jan.xlsx", month_2b("January"))
    line = "Remove this 2B, or check the December 2024 to January 2025 claim"
    screen.wrong("jan.xlsx", "Already claimed", line)
    screen.pick_file("Replace", "nov.xlsx", month_2b("November"))
    line = "A later month is filed, so this one can't be claimed"
    screen.wrong("nov.xlsx", "Too early", line)
    screen.title("New claim")
    screen.pick_file("Replace", "feb.xlsx", month_2b("February"))
    screen.title("February 2025")
    screen.pick_file("Upload files", "apr.xlsx", month_2b("April", "2025-26"))
    screen.title("February 2025 to April 2025")
    expect(screen.button("Upload the 2B of March 2025")).to_have_text("2B missing")
    screen.pick_file("Upload the 2B of March 2025", "mar.xlsx", month_2b("March"))
    expect(screen.page.get_by_text("2B missing")).to_have_count(0)

    screen.sees("20-03-2027")  # the first of its last days to claim
    expect(screen.page.get_by_text("3B due date")).to_have_count(0)  # as there's time
    screen.page.reload()  # the address is the claim's own by now
    screen.sees("20-03-2027")

    screen.link("Sample Footwear Exports").click()
    screen.button("Remove February 2025 to April 2025").click()
    screen.page.locator(".pop button").click()
    screen.message("Draft removed")


def month_2b(month, year="2024-25"):
    return samples.to_bytes(samples.gstr_2b(period=(month, year)))


def test_the_files(screen):
    screen.add_client()
    screen.start_claim()
    screen.pick_file("Upload files", "scan.xlsx", b"not Excel")  # it could be for any place
    screen.message("scan.xlsx not added. Upload an Excel file without a password")
    expect(screen.page.locator(".file.bad")).to_have_count(0)
    screen.pick_file("Upload the 2B", "wrong.xlsx", b"not Excel")
    screen.wrong("wrong.xlsx", "Can't read", "Upload an Excel file without a password")
    screen.pick_file("Replace", "master.xlsx", MASTER)
    screen.wrong("master.xlsx", "Wrong file", "Upload the 2B or a register")
    screen.pick_file("Replace", "march.xlsx", TWO_B)
    screen.title("March 2025")
    expect(screen.page.locator(".file.good")).to_have_count(1)
    expect(screen.page.locator(".file.bad")).to_have_count(0)
    expect(screen.button("Continue to review")).to_be_disabled()
    screen.page.get_by_label("This is the final 2B").check()
    expect(screen.button("Continue to review")).to_be_disabled()
    screen.pick_file("Upload the GSTR-1 of March 2025", "r1.json", b"{}")
    place = screen.page.locator(".slot[data-kind=GSTR-1] .file")
    expect(place).to_have_text("Wrong file")  # where it was uploaded
    screen.wrong("r1.json", "Wrong file", "Upload the GSTR-1 as downloaded from the portal")
    screen.pick_file("Replace", "r1.json", GSTR_1)
    expect(screen.page.locator(".file.good")).to_have_count(2)
    expect(screen.button("Continue to review")).to_be_enabled()
    register = samples.to_bytes(samples.register(SAMPLE.items))
    for _ in range(2):
        screen.pick_file("Upload files", "r.xlsx", register)
    screen.wrong("r.xlsx", "Uploaded twice", "Remove one, so its items don't double")
    screen.button("Remove").click()
    expect(screen.page.get_by_text("Uploaded twice")).to_have_count(0)


def test_a_file_is_read_in_the_place_it_was_uploaded(screen):
    """Also before the months are known, and the other places stay where they are."""
    screen.add_client()
    screen.start_claim()
    held = []

    def hold(route):
        held.append(route) if route.request.method == "POST" else route.continue_()

    screen.page.route("**/claims/*/files", hold)
    with screen.page.expect_request("**/claims/*/files"):
        screen.pick_file("Upload the 2B", "march.xlsx", TWO_B)
    expect(screen.page.locator(".slot[data-kind=GSTR-2B] .file")).to_have_text("Sending the file…")
    expect(screen.button("Upload the 2B")).to_have_count(0)
    expect(screen.button("Upload the GSTR-1")).to_be_visible()
    expect(screen.page.get_by_text("Reading", exact=True)).to_have_count(0)
    held[0].continue_()
    screen.title("March 2025")
    expect(screen.page.locator(".slot[data-kind=GSTR-2B] .file.good")).to_have_count(1)


def test_picking_the_months(screen):
    screen.add_client()
    screen.button("Add earlier claim").click()
    screen.pick_month(screen.page.get_by_label("From month"), "January 2025")
    screen.pick_month(screen.page.get_by_label("To month"), "January 2025")
    screen.button("Add").click()
    screen.message("Earlier claim added")
    screen.start_claim()
    first, last = screen.page.get_by_label("From month"), screen.page.get_by_label("To month")
    expect(first).to_have_text("February 2025")  # the next one to claim
    screen.pick_month(first, "January 2025")
    screen.button("Already claimed").click()
    screen.sees("Pick other months, or check the January 2025 claim")
    screen.link("Sample Footwear Exports").click()
    expect(screen.link("Continue New claim")).to_have_count(0)  # refused, so nothing was made

    screen.start_claim()
    screen.pick_month(last, "March 2025")
    screen.title("February 2025 to March 2025")
    expect(screen.page.get_by_text("2B missing")).to_have_count(0)  # nothing uploaded yet
    screen.pick_file("Upload the 2B of March 2025", "mar.xlsx", TWO_B)
    expect(screen.button("Upload the 2B of February 2025")).to_have_text("2B missing")
    screen.pick_file("Upload the purchase register", "register.xlsx", REGISTER)
    screen.sees("Add another")
    screen.pick_file("Upload the GSTR-1 of March 2025", "r1.json", GSTR_1)
    missing = screen.button("Upload the GSTR-1 of February 2025")
    expect(missing).to_have_text("GSTR-1 missing")
    screen.pick_month(first, "April 2025")
    screen.title("April 2025")
    expect(last).to_have_text("April 2025")
    expect(screen.page.locator(".files")).to_contain_text("March 2025Other month")  # its own line
    screen.wrong("mar.xlsx", "Other month", "Change From or To, or remove this 2B")
    screen.page.keyboard.press("Escape")
    screen.pick_month(last, "March 2025")
    screen.title("March 2025")
    screen.page.get_by_label("This is the final 2B").check()
    screen.page.get_by_label("These registers are for").check()
    expect(screen.button("Continue to review")).to_be_enabled()
    screen.button("Remove mar.xlsx").click()
    screen.sees("March 2025")
    expect(screen.button("Upload the 2B of March 2025")).to_be_visible()  # its place stays


def test_a_place_for_the_suggested_month(screen):
    """Uploading there picks that month, so another month's 2B doesn't change it."""
    screen.add_client()
    screen.button("Add earlier claim").click()
    screen.pick_month(screen.page.get_by_label("From month"), "January 2025")
    screen.pick_month(screen.page.get_by_label("To month"), "January 2025")
    screen.button("Add").click()
    screen.message("Earlier claim added")
    screen.start_claim()
    screen.pick_file("Upload the 2B of February 2025", "mar.xlsx", TWO_B)
    screen.title("February 2025")
    screen.wrong("mar.xlsx", "Other month", "Change From or To, or remove this 2B")
    expect(screen.page.locator(".files")).not_to_contain_text("March 2025")


def test_dropping_all_the_files_at_once(screen):
    screen.add_client()
    screen.link("New claim").click()
    screen.title("New claim")
    files = {"2b.xlsx": list(TWO_B), "register.xlsx": list(REGISTER)}
    files |= {name: list(content) for name, content in OUTWARD.items()}
    screen.page.evaluate(
        """files => {
          const dataTransfer = new DataTransfer();
          for (const [name, bytes] of Object.entries(files))
            dataTransfer.items.add(new File([new Uint8Array(bytes)], name));
          for (const name of ["dragover", "drop"])
            document.querySelector("main").dispatchEvent(
              new DragEvent(name, { dataTransfer, bubbles: true, cancelable: true }));
        }""",
        files,
    )
    screen.title("March 2025")
    screen.page.get_by_label("These registers are for").check()
    screen.page.get_by_label("This is the final 2B").check()
    expect(screen.button("Continue to review")).to_be_enabled()
    screen.link("Sample Footwear Exports").click()
    expect(screen.link("Continue March 2025")).to_have_count(1)  # one claim, not one for each file


def test_opening_the_screen_makes_no_claim(screen):
    screen.add_client()
    screen.start_claim()
    screen.link("Sample Footwear Exports").click()
    screen.sees("No claims yet")


def test_the_status_list(screen):
    screen.to_review()
    screen.choose("BP/2", "Unusual rate 15%")
    expect(screen.cell("BP/2", "Tax Rate")).to_be_focused()
    screen.status("BP/2").click()
    screen.sees("This invoice isn't in the purchase register, so the tool has only 2B's total.")
    screen.sees("There was no such GST rate on the invoice's date")
    screen.page.keyboard.press("Escape")
    expect(screen.page.locator(".pop")).to_have_count(0)

    # Grey only under the mouse, or with the arrow keys
    screen.page.mouse.move(700, 60)
    screen.status("BP/2").click()
    pop, items = screen.page.locator(".pop"), screen.page.locator(".pop > button")
    clear, grey = "rgba(0, 0, 0, 0)", "rgb(242, 242, 242)"
    for n in range(items.count()):
        expect(items.nth(n)).to_have_css("background-color", clear)
    items.nth(1).hover()
    expect(items.nth(1)).to_have_css("background-color", grey)
    expect(items.nth(0)).to_have_css("background-color", clear)
    screen.status("BP/2").click()  # a second click closes it
    expect(pop).to_have_count(0)


def test_2b_is_wrong(screen):
    screen.to_review()
    use_bill = "2B is wrong, use the bill's"
    for name, typed in (
        ("Taxable Value", "50000"),
        ("Central Tax", "4500"),
        ("State/UT Tax", "4500"),
    ):
        screen.type("NS/2207", name, typed)
    expect(screen.status("NS/2207")).to_contain_text("More than 2B")
    screen.status("NS/2207").click()
    screen.sees("The refund is only for what's in 2B, so 1A can't have more.")
    expect(screen.page.locator(".picks button").filter(has_text=use_bill)).to_have_count(0)
    screen.page.keyboard.press("Escape")

    for name, typed in (
        ("Taxable Value", "40000"),
        ("Central Tax", "3600"),
        ("State/UT Tax", "3600"),
    ):
        screen.type("NS/2207", name, typed)
    expect(screen.status("NS/2207")).to_contain_text("Doesn't add up to 2B")
    screen.status("NS/2207").click()
    screen.page.keyboard.press("Escape")
    screen.choose("NS/2207", use_bill)
    screen.message("NS/2207 uses the bill's amounts")
    expect(screen.status("NS/2207")).to_contain_text("Bill's amounts used")
    screen.status("NS/2207").click()
    screen.sees("You confirmed that 2B is wrong, so 1A has the bill's amounts.")
    screen.page.keyboard.press("Escape")
    screen.button("Undo").click()
    expect(screen.status("NS/2207")).to_contain_text("Doesn't add up to 2B")


def test_a_bill_entered_more_than_once(screen):
    box = samples.Item(samples.BLUEFERN, "BP/1", "05/03/2025", "Boxes", "4819", 1000, 12)
    leather = samples.Item(samples.BLUEFERN, "BP/3", "05/03/2025", "Seats", "4820", 9000, 28)
    items = [box, replace(box, hsn="4820"), leather, leather]
    screen.to_review(register=samples.to_bytes(samples.register(items)))
    screen.status("BP/1").first.click()
    error = "Entered more than once?"
    picks = screen.page.locator(f".pop > button:has-text('{error}') + .picks button")
    expect(picks).to_have_text(["4819", "4820"])
    screen.sees("1,000.00, the same as 2B, so the invoice may be entered more than once")
    picks.nth(1).click()
    screen.message("BP/1 equals 2B")
    expect(screen.status("BP/1")).to_have_count(1)
    expect(screen.cell("BP/1", "HSN/SAC")).to_have_value("4820")
    expect(screen.cell("BP/1", "Taxable Value")).to_have_value("1,000.00")
    screen.button("Undo").click()  # the same from the cell: it does more than put the HSN in
    cell = re.compile("^Choices, HSN.SAC for .*BP.1$")
    screen.page.get_by_role("button", name=cell).first.click()
    screen.page.get_by_role("option", name="4820").click()
    screen.message("BP/1 equals 2B")
    expect(screen.status("BP/1")).to_have_count(1)
    screen.status("BP/3").click()
    screen.sees("Remove the extra entry from your books")


def test_picking_an_hsn(screen):
    """The HSNs in the master are buttons in line with the error's own text."""
    screen.to_review()
    for number, hsn, category in (("BP/1", "4819", "Inputs"), ("BP/3", "4820", "Capital Goods")):
        screen.type(number, "HSN/SAC", hsn)
        screen.type(number, "Category", category)
        expect(screen.status(number)).not_to_contain_text("missing")
    screen.status("BP/2").click()
    error = screen.page.locator(".pop > button").filter(has_text="Choose the HSN")
    picks = screen.page.locator(".pop > button:has-text('Choose the HSN') + .picks button")
    expect(picks).to_have_text(["4819Inputs", "4820Capital Goods"])
    first, second = picks.nth(0).bounding_box(), picks.nth(1).bounding_box()
    assert first["x"] == error.locator("strong").bounding_box()["x"]
    assert first["y"] == second["y"]

    keys = screen.page.keyboard
    keys.press("Escape")
    screen.page.get_by_role("button", name=re.compile("^Choices, HSN.SAC for .*BP.2$")).click()
    options = screen.page.get_by_role("option")
    expect(options).to_have_text(["4819Inputs", "4820Capital Goods"])
    keys.press("Escape")
    screen.status("BP/2").click()
    picks.nth(0).focus()
    keys.press("ArrowRight")
    expect(picks.nth(1)).to_be_focused()
    keys.press("Enter")
    expect(screen.page.locator(".pop")).to_have_count(0)
    expect(screen.cell("BP/2", "HSN/SAC")).to_have_value("4820")
    expect(screen.cell("BP/2", "Category")).to_have_text("Capital Goods")


def test_removing_a_row_or_the_invoice(screen):
    """Both are side by side at the bottom, below a line."""
    screen.to_review()
    screen.type("NS/2215", "Taxable Value", "10000")
    screen.status("NS/2215").click()
    both = screen.page.locator(".picks.of-row button")
    expect(both).to_have_text(["Remove this row", "Leave out invoice (both rows)"])
    expect(screen.page.locator(".picks")).to_have_count(1)
    assert both.nth(0).bounding_box()["y"] == both.nth(1).bounding_box()["y"]
    both.nth(1).click()
    screen.message("NS/2215 left out")
    for place in (0, 1):
        expect(screen.status("NS/2215", place)).to_have_text("Left out")
    screen.choose("NS/2215", "Bring back invoice (both rows)")
    expect(screen.status("NS/2215")).to_contain_text("More than 2B")

    screen.button("Add row").click()  # to the row just clicked
    for name, typed in (("HSN/SAC", "640620"), ("Tax Rate", "5"), ("Taxable Value", "100")):
        screen.box.get_by_label(name, exact=True).fill(typed)
    screen.pick(screen.box.get_by_label("Category", exact=True), "Inputs")
    screen.button("Add").click()
    screen.message("Row added to NS/2215")
    screen.status("NS/2215").click()
    expect(both).to_have_text(["Remove this row", "Leave out invoice (all 3 rows)"])
    assert both.nth(0).bounding_box()["y"] == both.nth(1).bounding_box()["y"]


def test_scrolling_with_a_list_open(screen):
    screen.to_review()
    screen.page.set_viewport_size({"width": 1440, "height": 560})
    pop, sheet = screen.page.locator(".pop"), screen.page.locator(".scroll")
    top = "box => box.scrollTop"

    def apart():
        """How far the list is from its Status, to the right and down."""
        status, box = screen.status("BP/2").bounding_box(), pop.bounding_box()
        across = box["x"] - status["x"] - status["width"]
        # Moved up if it doesn't fit below
        fits = min(status["y"], 560 - box["height"] - 12)
        return round(across), round(box["y"] - fits)

    sheet.evaluate("box => { box.scrollTop = 120 }")
    screen.status("BP/2").click()
    assert apart() == (6, 0)
    pop.hover()  # the wheel works with the mouse on the list itself
    screen.page.mouse.wheel(0, 40)
    screen.page.wait_for_timeout(200)
    assert sheet.evaluate(top) == 160
    assert apart() == (6, 0)
    screen.page.mouse.move(1200, 400)  # and on the sheet
    screen.page.mouse.wheel(0, -60)
    screen.page.wait_for_timeout(200)
    assert sheet.evaluate(top) == 100
    assert apart() == (6, 0)

    screen.status("NS/2207").click()  # another opens at once, without closing the first
    expect(pop).to_have_count(1)
    expect(pop).to_contain_text("NS/2207")
    sheet.evaluate("box => { box.scrollTop = box.scrollHeight }")  # until its row is gone
    expect(pop).to_have_count(0)


def test_pointing_at_a_status(screen):
    """An error opens without a click, and the client can go on typing meanwhile."""
    screen.to_review()
    mouse, pop = screen.page.mouse, screen.page.locator(".pop")
    cell = screen.cell("NS/2207", "Taxable Value")
    cell.focus()
    screen.status("BP/2").hover()
    expect(pop).to_contain_text("Unusual rate 15%")
    expect(cell).to_be_focused()
    pop.hover()  # the mouse can go to it, as its errors can be clicked
    screen.page.wait_for_timeout(400)
    expect(pop).to_have_count(1)
    mouse.move(1200, 60)
    expect(pop).to_have_count(0)

    screen.status("BP/2").hover()
    expect(pop).to_have_count(1)
    screen.page.keyboard.press("Escape")
    expect(pop).to_have_count(0)

    # Down the column, one after another
    for number in ("BP/1", "BP/2", "BP/3"):
        screen.status(number).hover()
        expect(pop).to_have_count(1)
        expect(pop).to_contain_text(number)

    # A click keeps it open, and nothing opens over it
    mouse.move(1200, 60)
    screen.status("BP/2").hover()
    expect(pop).to_have_count(1)
    screen.status("BP/2").click()
    screen.status("BP/3").hover()
    screen.page.wait_for_timeout(500)
    expect(pop).to_have_count(1)
    expect(pop).to_contain_text("BP/2")
    screen.status("BP/2").click()
    screen.page.wait_for_timeout(400)
    expect(pop).to_have_count(0)


def test_the_calendars(screen):
    screen.to_review()
    calendar = screen.page.get_by_role("dialog", name="Calendar")
    keys = screen.page.keyboard
    date = screen.cell("NS/2207", "Date")
    was = date.input_value()
    opener = screen.row("NS/2207").get_by_label("Calendar, Date")
    opener.click()
    expect(calendar.locator("[aria-pressed=true]")).to_have_text(str(int(was[:2])))
    calendar.get_by_label("Earlier month").click()
    calendar.get_by_label("pick another month").click()
    calendar.get_by_label("January 2025", exact=True).click()
    calendar.get_by_label("31 January 2025", exact=True).click()
    expect(calendar).to_have_count(0)
    expect(date).to_have_value("31-01-2025")
    screen.button("Undo").click()
    expect(date).to_have_value(was)

    # From the keyboard, over the end of a month
    screen.type("NS/2207", "Date", "31-01-2025")
    opener.focus()
    keys.press("Enter")
    keys.press("PageDown")
    expect(calendar.get_by_label("28 February 2025", exact=True)).to_be_focused()
    keys.press("ArrowRight")
    expect(calendar.get_by_label("1 March 2025", exact=True)).to_be_focused()
    for _ in range(5):  # both arrows, the month, the year, and back
        keys.press("Tab")
    expect(calendar.get_by_label("1 March 2025", exact=True)).to_be_focused()
    keys.press("Escape")
    expect(calendar).to_have_count(0)
    expect(opener).to_be_focused()
    expect(date).to_have_value("31-01-2025")

    period = screen.row("NS/2207").get_by_label("Calendar, GSTR-2B Return Period")
    screen.pick_month(period, "February 2025")
    expect(screen.cell("NS/2207", "GSTR-2B Return Period")).to_have_value("02-2025")

    # A year is one click from the days, and comes back to them
    opener.click()
    calendar.get_by_label("pick another year").click()
    expect(calendar.get_by_label("2016", exact=True)).to_have_count(0)
    calendar.get_by_label("2018", exact=True).click()
    expect(calendar.get_by_label("31 January 2018", exact=True)).to_be_focused()
    calendar.get_by_label("pick another year").click()
    for key in ("ArrowRight", "ArrowDown", "Enter"):
        keys.press(key)
    expect(calendar.get_by_label("31 January 2022", exact=True)).to_be_focused()
    keys.press("Escape")

    # Nothing before GST
    period.click()
    for _ in range(8):
        calendar.get_by_label("Earlier year").click()
    expect(calendar.get_by_label("Earlier year")).to_be_disabled()
    expect(calendar.get_by_label("June 2017", exact=True)).to_be_disabled()
    expect(calendar.get_by_label("July 2017", exact=True)).to_be_enabled()


def test_leaving_out_and_undoing(screen):
    screen.to_review()
    screen.choose("NS/2207", "Leave out invoice")
    screen.message("NS/2207 left out")
    expect(screen.status("NS/2207")).to_have_text("Left out")
    screen.choose("NS/2207", "Bring back invoice")
    expect(screen.status("NS/2207")).to_have_text("Ready")

    screen.type("NS/2207", "Taxable Value", "100")
    screen.errors(6)
    screen.choose("NS/2207", "Use 2B's amounts")
    screen.errors(5)
    expect(screen.cell("NS/2207", "Taxable Value")).to_have_value("48,200.00")
    screen.button("Undo").click()
    screen.message("Undone")
    screen.errors(6)

    screen.type("KA/5481", "Name of Supplier", "Kestrel")
    screen.status("KA/5481").click()
    screen.sees("Name of Supplier is Kestrel Adhesives in 2B")
    screen.page.get_by_role("button", name="Put 2B's details back", exact=True).click()
    expect(screen.cell("KA/5481", "Name of Supplier")).to_have_value("Kestrel Adhesives")


def test_confirming_a_rate(screen):
    """An unusual rate that's right on the bill: typed again, or only Enter on it."""
    screen.to_review()
    screen.type("BP/2", "HSN/SAC", "4819")
    screen.type("BP/2", "Category", "Inputs")
    expect(screen.status("BP/2")).to_have_text("Unusual rate 15%")
    screen.type("BP/2", "Tax Rate", "15")
    expect(screen.status("BP/2")).to_have_text("Ready")
    screen.button("Undo").click()
    expect(screen.status("BP/2")).to_have_text("Unusual rate 15%")
    screen.cell("BP/2", "Tax Rate").press("Enter")
    expect(screen.status("BP/2")).to_have_text("Ready")


def test_headings_stay(screen):
    """Sr. No. and Status stay in view while the sheet moves sideways, headings too."""
    screen.to_review()
    screen.page.locator(".scroll").evaluate("box => { box.scrollLeft = 1500 }")
    for heading in ("Sr. No.", "Status"):
        cell = screen.page.get_by_role("columnheader", name=heading, exact=True)
        on_top = """cell => {
            const { x, y, width, height } = cell.getBoundingClientRect();
            return cell.contains(document.elementFromPoint(x + width / 2, y + height / 2));
        }"""
        assert cell.evaluate(on_top)


def test_dropdowns(screen):
    """They work from the keyboard, and close by themselves."""
    screen.to_review()
    keys, options = screen.page.keyboard, screen.page.get_by_role("option")
    category = screen.cell("BP/1", "Category")
    category.focus()
    keys.press("ArrowDown")
    expect(options).to_have_text(["Inputs", "Input Services", "Capital Goods"])
    keys.press("ArrowDown")
    expect(options.nth(0)).to_be_focused()
    keys.press("Escape")
    expect(options).to_have_count(0)
    expect(category).to_be_focused()
    expect(category).to_have_text("Pick one")
    keys.press("ArrowDown")
    keys.type("cap")
    keys.press("Enter")
    expect(category).to_have_text("Capital Goods")
    expect(category).to_be_focused()
    category.click()
    screen.page.mouse.click(700, 60)
    expect(options).to_have_count(0)


def test_every_box_looks_the_same_in_use(screen):
    """A black border and nothing around it, for the search as for the others."""
    ink = "rgb(0, 0, 0)"

    def look(box):
        box.focus()
        expect(box).to_have_css("border-color", ink)
        expect(box).to_have_css("outline-style", "none")

    screen.to_review()
    look(screen.page.get_by_role("searchbox"))
    look(screen.cell("BP/1", "Taxable Value"))
    look(screen.cell("BP/1", "HSN/SAC"))  # with an error
    look(screen.cell("BP/1", "Category"))


def test_nothing_is_square(screen):
    """No part the browser draws itself, and every button and box has round corners."""
    square = """() => [...document.querySelectorAll(
        "button, input, .b, .card, .file, .pill, .float, dialog")]
        .filter((part) => part.checkVisibility()
            && parseFloat(getComputedStyle(part).borderRadius) < 18)
        .map((part) => part.outerHTML.slice(0, 80))"""
    drawn = "select, input[type=date], input[type=month], input[type=number]"

    def look():
        assert screen.page.evaluate(square) == []
        expect(screen.page.locator(drawn)).to_have_count(0)

    screen.button("Add client").click()
    look()
    screen.button("Close").click()
    screen.to_review()
    screen.status("BP/2").click()
    look()
    screen.page.keyboard.press("Escape")
    screen.link("March 2025").click()
    screen.title("March 2025")
    look()
    screen.link("Sample Footwear Exports").click()
    screen.button("Add earlier claim").click()
    look()
    screen.button("Close").click()
    screen.link("New claim").click()
    screen.title("New claim")
    look()


def test_the_steps(screen):
    screen.to_review()
    steps = screen.page.get_by_role("list", name="Steps of the claim")
    expect(steps.locator("[aria-current=step]")).to_have_text("2Review")
    steps.get_by_role("link", name="Files").click()
    screen.title("March 2025")
    expect(steps.locator("[aria-current=step]")).to_have_text("1Files")


def test_recheck(screen):
    screen.to_review()
    screen.type("HF-118", "HSN/SAC", "640620")
    expect(screen.status("HF-118")).to_have_text("Category missing")
    screen.button("Recheck").click()
    screen.message("Rechecked 9 rows. 5 rows have errors")
    expect(screen.button("Recheck")).to_be_enabled()


def test_adding_an_item(screen):
    """From the error of a mixed invoice: its GSTIN and number are there already."""
    screen.to_review()
    cell = screen.page.get_by_label
    screen.choose("BP/2", "Add row")
    expect(cell("GSTIN of Supplier", exact=True)).to_have_value(samples.BLUEFERN[1])
    expect(cell("No./B/E No.", exact=True)).to_have_value("BP/2")
    screen.box.get_by_text("Bluefern Packaging, Invoice/Bill of Entry, 05-03-2025").click()
    cell("HSN/SAC", exact=True).fill("4819")
    cell("Tax Rate", exact=True).fill("12")
    cell("Taxable Value", exact=True).fill("4000")
    cell("Taxable Value", exact=True).press("Tab")
    expect(cell("Central Tax", exact=True)).to_have_value("240.00")  # filled by the tool
    expect(cell("Total Tax Paid", exact=True)).to_have_value("480.00")
    expect(screen.box.locator(".error")).to_have_count(0)
    screen.button("Add").click()
    expect(screen.box.locator(".error")).to_have_count(1)
    screen.pick(cell("Category", exact=True), "Inputs")
    screen.button("Add").click()
    screen.message("Row added to BP/2. Saved to the master")
    expect(screen.box).to_have_count(0)
    expect(screen.cell("BP/2", "Taxable Value", 1)).to_have_value("4,000.00")
    screen.choose("BP/2", "Remove this row", 1)
    screen.message("Row removed")
    expect(screen.row("BP/2", 1)).to_have_count(0)


def test_the_add_row_button(screen):
    """Blank if no row was clicked, and the tab stays as it was."""
    screen.to_review()
    screen.button("Ready 4").click()
    screen.button("Add row").click()
    cell, keys = screen.page.get_by_label, screen.page.keyboard
    gstin = cell("GSTIN of Supplier", exact=True)
    expect(gstin).to_be_focused()
    expect(gstin).to_have_value("")
    gstin.fill(samples.BLUEFERN[1])
    cell("No./B/E No.", exact=True).fill("BP/99")
    screen.button("Add").click()
    screen.sees("Not in 2B")

    # Escape closes only a list that's open in it, then the pop-up
    cell("Category", exact=True).click()
    expect(screen.page.get_by_role("option")).to_have_count(3)
    keys.press("Escape")
    expect(screen.page.get_by_role("option")).to_have_count(0)
    expect(screen.box).to_be_visible()
    keys.press("Escape")
    expect(screen.box).to_have_count(0)
    expect(screen.button("Ready 4")).to_have_attribute("aria-pressed", "true")
    expect(screen.page.locator("tbody tr")).to_have_count(4)


def test_fast_typing(screen):
    """Nothing typed is lost, even while earlier answers are still on their way."""
    screen.to_review()
    screen.page.route("**/inward/rows/*", lambda route: (screen.page.wait_for_timeout(150),
                                                          route.continue_()))  # fmt: skip
    for column, typed in (("HSN/SAC", "4819"), ("Tax Rate", "18"), ("Cess", "12")):
        screen.cell("BP/1", column).fill(typed)
    screen.cell("BP/1", "Port Code").fill("INCOK")
    screen.page.wait_for_timeout(900)
    expect(screen.cell("BP/1", "Port Code")).to_have_value("INCOK")
    expect(screen.cell("BP/1", "HSN/SAC")).to_have_value("4819")
    expect(screen.cell("BP/1", "Cess")).to_have_value("12.00")
    screen.cell("BP/1", "Port Code").press("Enter")
    screen.page.wait_for_timeout(500)
    screen.page.reload()
    for column, saved in (("Port Code", "INCOK"), ("HSN/SAC", "4819"), ("Cess", "12.00")):
        expect(screen.cell("BP/1", column)).to_have_value(saved)


def test_changed_by_someone_else(screen, chromium):
    screen.to_review()
    other = chromium.new_page()
    other.context.add_cookies(screen.page.context.cookies())
    other.goto(screen.page.url)
    other.locator('input[aria-label="HSN/SAC for Bluefern Packaging BP/1"]').fill("4819")
    other.keyboard.press("Enter")
    expect(other.locator(".pill", has_text="Category missing")).to_have_count(1)
    other.close()
    screen.type("BP/1", "HSN/SAC", "4820")
    screen.message("Changed by someone else. See the new value, then change it again")
    expect(screen.cell("BP/1", "HSN/SAC")).to_have_value("4819")


def test_filter_and_search(screen):
    screen.to_review()
    screen.button("Errors 5").click()
    expect(screen.page.locator("tbody tr")).to_have_count(5)
    screen.type("HF-118", "HSN/SAC", "996511")
    expect(screen.status("HF-118")).to_have_text("Ready")
    expect(screen.button("Errors 4")).to_be_visible()
    expect(screen.page.locator("tbody tr")).to_have_count(5)  # a changed row stays
    screen.button("Errors 4").click()  # until a tab, a filter or a search is used
    expect(screen.page.locator("tbody tr")).to_have_count(4)
    screen.page.get_by_role("searchbox").fill("bp/3")
    expect(screen.page.locator("tbody tr")).to_have_count(1)
    screen.page.get_by_role("searchbox").fill("nothing like this")
    screen.sees("No match")


def test_only_the_columns_to_correct(screen):
    """The whole 1A, or only what has to be corrected, whichever the client wants."""
    screen.to_review()
    heads, short = screen.page.locator(".sheet th"), screen.button("Flagged")
    bill = ["Sr. No.", "Status", "Name of Supplier", "No./B/E No.", "Taxable Value"]
    whole = heads.all_inner_texts()
    assert len(whole) == 22
    expect(short).to_have_count(0)  # only under Errors
    screen.button("Errors 5").click()
    expect(heads).to_have_count(22)
    short.click()
    expect(heads).to_have_text([*bill, "HSN/SAC", "Tax Rate"])
    box = screen.page.locator(".scroll")
    assert box.evaluate("box => box.scrollWidth <= box.clientWidth")  # nothing off to the side

    # A column comes once it's needed
    screen.type("BP/1", "HSN/SAC", "4819")
    expect(heads).to_have_text([*bill, "HSN/SAC", "Tax Rate", "Category of Inward Supplies"])
    screen.type("BP/1", "Category", "Inputs")
    expect(heads).to_have_text([*bill, "HSN/SAC", "Tax Rate"])

    # It stays on, for the next time too, and All is always the whole sheet
    screen.page.reload()
    screen.button("Errors 4").click()
    expect(heads).to_have_count(7)
    screen.button("All 9").click()
    expect(heads).to_have_count(22)
    screen.button("Errors 4").click()
    short.click()
    expect(heads).to_have_text(whole)


def test_the_status_filter(screen):
    screen.to_review()
    rows, options = screen.page.locator("tbody tr"), screen.page.get_by_role("option")
    status = screen.page.get_by_label("Filter by status")
    expect(status).to_have_text("All statuses")
    status.click()
    expect(options).to_have_text(["All statuses", "HSN missing5", "Unusual rate1", "Ready4"])
    screen.page.keyboard.press("Escape")

    # Several at once. The list stays open meanwhile
    status.click()
    options.filter(has_text="Unusual rate").click()
    expect(rows).to_have_count(1)
    options.filter(has_text="Ready").click()
    expect(rows).to_have_count(5)
    expect(status).to_have_text("Unusual rate, Ready")
    expect(options.and_(screen.page.locator("[aria-selected=true]"))).to_have_count(2)
    expect(options.locator(".circle")).to_have_count(4)  # it shows that several can be ticked
    options.filter(has_text="Unusual rate").click()  # a second click takes it off
    expect(rows).to_have_count(4)
    options.filter(has_text="All statuses").click()
    expect(rows).to_have_count(9)
    options.filter(has_text="HSN missing").click()
    screen.page.mouse.click(700, 60)
    expect(options).to_have_count(0)
    expect(rows).to_have_count(5)
    screen.button("Errors 5").click()  # another tab clears it
    expect(status).to_have_text("All errors")

    screen.button("Ready 4").click()
    expect(status).to_have_text("All ready")
    status.click()
    expect(options).to_have_text(["All ready", "Ready4"])
    screen.page.keyboard.press("Escape")

    screen.button("Errors 5").click()
    status.click()
    options.filter(has_text="Unusual rate").click()
    screen.page.keyboard.press("Escape")
    expect(status).to_have_text("Unusual rate")
    expect(status).to_have_class("b only-icon dark")  # black while it's on
    expect(rows).to_have_count(1)
    # It stays through each of its errors, and the next error is never lost
    screen.type("BP/2", "Tax Rate", "12")
    expect(screen.status("BP/2")).to_contain_text("HSN missing")
    screen.type("BP/2", "HSN/SAC", "4819")
    expect(screen.status("BP/2")).not_to_contain_text("HSN missing")
    expect(status).to_have_text("Unusual rate")
    expect(rows).to_have_count(1)
    screen.button("Undo").click()
    expect(screen.status("BP/2")).to_contain_text("HSN missing")
    expect(rows).to_have_count(1)
    # After Recheck, no row has it, so the rest of the errors are shown
    screen.button("Recheck").click()
    expect(status).to_have_text("All errors")
    expect(status).to_have_class("b only-icon")
    expect(rows).to_have_count(5)


def test_an_added_row_stays_with_its_invoice(screen):
    screen.to_review()
    screen.page.get_by_label("Filter by status").click()
    screen.page.get_by_role("option").filter(has_text="Unusual rate").click()
    screen.page.keyboard.press("Escape")
    rows = screen.page.locator("tbody tr")
    expect(rows).to_have_count(1)
    screen.choose("BP/2", "Add row")
    for name, typed in (("HSN/SAC", "4819"), ("Tax Rate", "18"), ("Taxable Value", "5000")):
        screen.box.get_by_label(name, exact=True).fill(typed)
    screen.pick(screen.box.get_by_label("Category", exact=True), "Inputs")
    screen.button("Add").click()
    expect(rows).to_have_count(2)
    screen.type("BP/2", "Tax Rate", "12")
    expect(rows).to_have_count(2)


def test_a_long_sheet(screen):
    """Only the rows in view are drawn, and the others come while scrolling."""
    many = [
        samples.Invoice(samples.NORTHGATE, f"L/{n}", "05/03/2025", 1000 + n, igst=0, cgst=0)
        for n in range(1500)
    ]
    screen.add_client()
    screen.start_claim()
    screen.fill(samples.to_bytes(samples.gstr_2b(many)), None)
    expect(screen.button("All 1500")).to_be_visible()
    assert screen.page.locator("tbody tr").count() < 60
    sheet = screen.page.locator(".scroll")
    sheet.evaluate("box => { box.scrollTop = box.scrollHeight }")
    expect(screen.cell("L/1499", "Taxable Value")).to_have_value("2,499.00")
    expect(screen.status("L/1499")).to_be_in_viewport()
    screen.type("L/1499", "HSN/SAC", "640620")
    expect(screen.status("L/1499")).not_to_contain_text("HSN missing")
    sheet.evaluate("box => { box.scrollTop = box.scrollHeight / 2 }")
    expect(screen.status("L/750")).to_be_in_viewport()


def test_scrolling_stays_where_it_is(screen):
    """At the top, at the bottom and in between, the sheet moves only when the client moves it."""
    many = [
        samples.Invoice(samples.NORTHGATE, f"L/{n}", "05/03/2025", 1000 + n, igst=0, cgst=0)
        for n in range(1200)
    ]
    screen.add_client()
    screen.start_claim()
    screen.fill(samples.to_bytes(samples.gstr_2b(many)), None)
    expect(screen.button("All 1200")).to_be_visible()
    sheet = screen.page.locator(".scroll")

    def at():
        return sheet.evaluate("box => box.scrollTop")

    def move_to(place):
        sheet.evaluate("(box, place) => { box.scrollTop = place }", place)
        before = at()
        screen.page.wait_for_timeout(250)
        assert at() == before

    end = sheet.evaluate("box => box.scrollHeight - box.clientHeight")
    for place in (end, 0, 30_000, 700, 460, 440, 300, 100, 0, end, end - 500, 20_000, 0):
        move_to(place)
    screen.page.mouse.move(700, 600)
    for wheel in [2500] * 4 + [-400] * 30:
        screen.page.mouse.wheel(0, wheel)
        screen.page.wait_for_timeout(40)
    screen.page.wait_for_timeout(400)
    assert at() == 0
    expect(screen.status("L/0")).to_be_in_viewport()


def test_when_the_tool_is_closed(screen):
    screen.add_client()
    screen.page.route("**/api/**", lambda route: route.abort())
    screen.link("New claim").click()
    screen.sees("Check that its window is still open, then try again")


# --- The tour for a new user --------------------------------------------------------------


def test_the_outward_master(screen):
    """A file goes into it as in the inward one, and its errors are corrected there."""
    screen.add_client()
    screen.button("Master 0").click()
    screen.button("Outward 0").click()
    screen.pick_file("Upload master", "m.xlsx", samples.to_bytes(samples.items([])))
    screen.message("No rows in this file. Fill in its items, then upload it again")
    rows = [("BAG", 4202), ("GLUE", 3506), ("SANDAL C", 640299), ("SANDAL C", 640110), ("SOCK", "")]
    screen.pick_file("Upload master", "m.xlsx", samples.to_bytes(samples.items(rows)))
    screen.message("Master uploaded. 3 rows have errors, shown first")
    expect(screen.button("Master 5")).to_be_visible()
    lines, cells = screen.page.locator("tbody tr"), screen.page.locator("td[data-field=item] input")
    assert [cell.input_value() for cell in cells.all()] == ["SANDAL C"] * 2 + [
        "SOCK",
        "BAG",
        "GLUE",
    ]
    expect(lines.nth(0)).to_contain_text("Two HSNs")
    expect(lines.nth(2)).to_contain_text("HSN missing")
    screen.page.get_by_label("HSN/SAC, SOCK").fill("6115")
    screen.page.keyboard.press("Tab")
    expect(lines.nth(2)).to_contain_text("Ready")
    expect(cells.nth(2)).to_have_value("SOCK")  # it stays in its place
    lines.nth(1).get_by_role("button", name="Remove SANDAL C").click()
    expect(screen.button("Master 4")).to_be_visible()
    expect(lines.filter(has_text="Ready")).to_have_count(4)


def test_an_extended_due_date(screen):
    """It's asked for only once the time is over, and stays if it was changed."""
    screen.add_client()
    screen.start_claim()
    old = samples.to_bytes(samples.gstr_2b(period=("April", "2023-24")))
    screen.pick_file("Upload files", "2b.xlsx", old)
    screen.title("April 2023")
    over = "Time barred"
    screen.button(over).click()
    screen.sees("It's more than 2 years since the 3B due date")
    screen.page.keyboard.press("Escape")
    screen.sees("20-05-2025")
    due = screen.page.get_by_label("3B due date of April 2023", exact=True)
    for typed, error in (("soon", "Date missing"), ("21-05-2023", over)):
        due.fill(typed)
        due.press("Tab")
        screen.sees(error)
        expect(screen.button("Continue to review")).to_be_disabled()
    late = date.today().replace(day=1) - timedelta(days=300)
    due.fill(f"{late:%d-%m-%Y}")
    due.press("Tab")
    expect(screen.page.get_by_text(over)).to_have_count(0)
    screen.page.reload()
    expect(due).to_have_value(f"{late:%d-%m-%Y}")
    screen.page.get_by_label("Calendar, 3B due date of April 2023").click()
    other = late.replace(day=25)
    screen.page.get_by_label(f"{other.day} {other:%B %Y}", exact=True).click()
    expect(due).to_have_value(f"{other:%d-%m-%Y}")


@pytest.mark.parametrize("new_user", [True])
def test_the_tour(screen):
    """Each button is explained once, on the first visit or the first time it's there."""
    screen.tours("Add client", "Account")
    screen.add_client()
    screen.tours("Claims", "Master", "17(5) list", "Add earlier claim", "New claim")
    screen.link("Clients").click()
    screen.tours("Open", "The bin")
    screen.page.reload()
    screen.link("Open Sample Footwear Exports").click()
    screen.title("Sample Footwear Exports")
    screen.button("Master 0").click()
    screen.tours("Inward and Outward", "Upload master", "Add row")
    screen.start_claim()
    screen.tours("From and To", "Upload files", "Continue to review")
    screen.pick_file("Upload files", "2b.xlsx", TWO_B)
    screen.tours("Final 2B")
    screen.page.get_by_label("This is the final 2B").check()
    screen.pick_file("Upload files", "r1.json", GSTR_1)
    screen.button("Continue to review").click()
    screen.title("Review March 2025", wait=30)
    screen.tours("Inward and Outward", "Status", "All, Errors, Ready", "Filter", "Add row",
                 "Recheck", "Undo", "Export")  # fmt: skip
    screen.button(re.compile("^Errors")).click()
    screen.tours("Flagged")


@pytest.mark.parametrize("new_user", [True])
def test_skipping_the_tour(screen):
    expect(screen.tour).to_be_visible()
    screen.button("Add client").click()  # what it points at still works
    expect(screen.box).to_be_visible()
    expect(screen.tour).to_have_count(0)
    screen.button("Close").click()
    screen.add_client()
    screen.tour.get_by_role("button", name="Skip").click()
    screen.start_claim()
    screen.page.wait_for_timeout(600)
    expect(screen.tour).to_have_count(0)  # it's off on every screen
    screen.page.reload()
    screen.title("New claim")
    screen.button("What each button does").click()
    screen.tours("From and To", "Upload files", "Continue to review")


def test_the_tour_points_at_buttons_that_are_there():
    from app.config import SCREENS_FOLDER

    app = SCREENS_FOLDER / "app"
    words = (app / "tour.js").read_text("utf-8").split("const TIPS = {")[1].split("\n};")[0]
    known = {
        quoted or plain for quoted, plain in re.findall(r'^  (?:"([^"]+)"|(\w+)): \[', words, re.M)
    }
    screens = "\n".join(file.read_text("utf-8") for file in (app / "screens").rglob("*.js"))
    used = set(re.findall(r'(?:data-tip|\btip)="([^"]+)"', screens))
    used |= set(re.findall(r'"\), "([a-z-]+)"\)\}', screens)) | {
        f"tab-{name}" for name in ("claims", "master", "17(5) list")
    }
    assert used == known


# --- What isn't there ---------------------------------------------------------------------


def test_an_address_that_isnt_there(screen):
    screen.page.goto(f"{screen.address}/#/clients/99")
    screen.sees("Go back and open it again")
    screen.link("Go to Clients").click()
    screen.sees("No clients yet")


def test_the_words_match_the_backend():
    """The choices the screens know are the ones the backend offers, and so are the columns."""
    from app.config import SCREENS_FOLDER
    from app.export.reversals import FIELDS
    from app.inward.review.columns import COLUMNS
    from app.outward.review.columns import COLUMNS as OUTWARD_COLUMNS
    from app.review.marks import Choice

    def read(name):
        return (SCREENS_FOLDER / "app/screens" / name).read_text("utf-8")

    known = re.findall(r'^  ("[^"]+"): \(row', read("review/choices.js"), re.MULTILINE)
    assert {json.loads(name) for name in known} == set(Choice) - {Choice.KEEP_HSN}  # HSNs instead
    assert re.findall(r"^  (\w+): (?:text|amount)\(", read("review/columns.js"), re.M) == [*COLUMNS]
    assert OUTWARD_COLUMNS.keys() <= COLUMNS.keys()
    export = read("export.js")
    for field in FIELDS:
        assert all(part in export for part in field.split("."))
