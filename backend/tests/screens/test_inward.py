"""The suggested categories of the inward side, used as a client would."""

from dataclasses import replace

from playwright.sync_api import expect

from tests.inward.review import BLUEFERN, HARBOUR, INVOICES, SAMPLE
from tests.inward.test_suggestions import AGAIN, BOUGHT, GLUE, MACHINE, OTHER
from tests.samples import workbooks as samples

TWO_B = samples.to_bytes(samples.gstr_2b([*INVOICES, MACHINE, GLUE, AGAIN, OTHER], SAMPLE.notes))
REGISTER = samples.to_bytes(samples.register([*SAMPLE.items, *BOUGHT]))


def suggestions(screen):
    """The button, which has their number beside its name."""
    return screen.page.locator("[data-tip=use-suggestions]")


def test_suggested_categories(screen):
    screen.to_review(two_b=TWO_B, register=REGISTER)
    screen.errors(9)
    number = suggestions(screen).locator(".count").inner_text()
    suggestions(screen).click()
    expect(screen.page.locator("dialog h2")).to_have_text("Suggestions")
    expect(screen.page.locator("dialog .offer")).to_have_count(int(number))
    expect(screen.page.locator("dialog tbody tr")).to_have_text([
        "Use Inputs",
        "Bluefern Packaging640620Inputs1BP/1",
        "Use Capital Goods",
        "Bluefern Packaging8452Capital Goods1BP/4",
        "Use Inputs",
        "Bluefern Packaging3506Inputs2BP/5, BP/6",
    ])  # fmt: skip
    why = screen.page.locator("dialog .pop")
    for pill, reason in zip(
        screen.page.locator("dialog .pill").all(),
        (
            "Every other supplier with this HSN",
            "under Fixed Asset",
            "RAW MATERIALS item in",
        ),
        strict=True,
    ):
        pill.click()
        expect(why).to_contain_text("The master has no category for this supplier and HSN yet.")
        expect(why).to_contain_text(reason)
        pill.click()
        expect(why).to_have_count(0)

    ticks = screen.page.locator("dialog").get_by_role("checkbox")
    expect(ticks).to_have_count(6)
    for tick in ticks.all():
        expect(tick).not_to_be_checked()
    expect(screen.button("Fill")).to_be_disabled()
    ticks.nth(4).check()  # the heading of the last group
    expect(ticks.nth(5)).to_be_checked()
    expect(screen.page.locator("dialog").get_by_role("status")).to_have_text("Fills 2 rows")
    ticks.nth(4).uncheck()
    expect(ticks.nth(5)).not_to_be_checked()
    ticks.nth(1).check()
    expect(ticks.nth(0)).to_be_checked()  # as it's the only one under it
    ticks.nth(5).check()
    expect(screen.page.locator("dialog").get_by_role("status")).to_have_text("Fills 3 rows")
    screen.button("Fill").click()
    screen.sees("these 2 suppliers' HSNs get their category from the master every month")
    screen.page.get_by_text("Fill and save to the master").click()
    screen.message("Category filled on 3 rows. Saved to the master")
    expect(screen.page.locator("dialog")).to_have_count(0)
    expect(screen.cell("BP/5", "Category")).to_have_text("Inputs")
    screen.errors(6)
    screen.button("Undo").click()
    screen.errors(9)


def test_a_supplier_is_written_in_whole_words(screen):
    """Even where the pop-up is narrow, and many invoices want the room."""
    word = "Footwearcomponents"
    bills = [
        replace(GLUE, supplier=(f"Speciality {word} Enterprises", BLUEFERN[1]), number=f"BP/{n}")
        for n in range(5, 15)
    ]
    items = [replace(BOUGHT[2], number=bill.number) for bill in bills]
    two_b = samples.gstr_2b([*INVOICES, *bills], SAMPLE.notes)
    register = samples.register([*SAMPLE.items, *BOUGHT, *items])
    screen.to_review(two_b=samples.to_bytes(two_b), register=samples.to_bytes(register))
    screen.page.set_viewport_size({"width": 700, "height": 800})
    suggestions(screen).click()
    lines = """(cell, word) => {
        const text = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT).nextNode();
        const range = document.createRange();
        range.setStart(text, text.data.indexOf(word));
        range.setEnd(text, text.data.indexOf(word) + word.length);
        return range.getClientRects().length;
    }"""
    name = screen.page.locator("dialog .offer th", has_text=word).first
    assert name.evaluate(lines, word) == 1


def test_correcting_the_rate_or_the_tax_too(screen):
    """After one is changed, a small pop-up below the other offers what agrees with it."""
    screen.to_review()
    pop = screen.page.locator(".correction")
    tax, rate = screen.cell("NS/2207", "Central Tax"), screen.cell("NS/2207", "Tax Rate")

    def is_below(cell):
        above, box = cell.bounding_box(), pop.bounding_box()
        assert above["y"] + above["height"] + 4 == box["y"]
        assert box["x"] <= above["x"] and above["x"] + above["width"] <= box["x"] + box["width"]

    screen.type("NS/2207", "Tax Rate", "12")
    expect(pop).to_contain_text("Change the tax too?")
    expect(pop).to_contain_text("Tax now8,676.00Tax at 12%5,784.00")
    is_below(tax)
    screen.button("Keep 8,676.00").click()
    expect(pop).to_have_count(0)
    expect(tax).to_have_value("4,338.00")
    expect(screen.status("NS/2207")).to_contain_text("Tax doesn't match rate")

    # What's being typed when Use is clicked comes first, and gives a new suggestion
    screen.type("NS/2207", "Tax Rate", "5")
    expect(pop).to_contain_text("2,410.00")
    screen.cell("NS/2207", "Taxable Value").fill("40000")
    screen.button("Use 2,410.00").click()
    screen.button("Use 2,000.00").click()
    expect(tax).to_have_value("1,000.00")
    expect(screen.cell("NS/2207", "State/UT Tax")).to_have_value("1,000.00")
    expect(pop).to_have_count(0)
    for _ in range(4):
        screen.button("Undo").click()
    expect(rate).to_have_value("18")
    expect(tax).to_have_value("4,338.00")

    screen.type("NS/2207", "Central Tax", "1205")
    expect(screen.status("NS/2207")).to_contain_text("CGST and SGST differ")
    expect(pop).to_have_count(0)  # until both are typed
    screen.type("NS/2207", "State/UT Tax", "1205")
    expect(pop).to_contain_text("Change the rate too?")
    expect(pop).to_contain_text("Rate now18%Rate for this tax5%")
    is_below(rate)
    screen.page.keyboard.press("Escape")
    expect(pop).to_have_count(0)
    screen.button("Undo").click()
    screen.type("NS/2207", "State/UT Tax", "1205")
    screen.button("Use 5%").click()
    expect(rate).to_have_value("5")
    expect(pop).to_have_count(0)


def test_the_sheet_moves_to_show_what_to_correct(screen):
    screen.to_review()
    screen.page.set_viewport_size({"width": 800, "height": 700})
    screen.type("NS/2207", "Tax Rate", "12")
    expect(screen.page.locator(".correction")).to_be_visible()
    cell = screen.cell("NS/2207", "Central Tax").bounding_box()
    assert cell["x"] + cell["width"] <= 800 - 32


def test_leaving_out_all_with_an_error(screen):
    freight = [
        samples.Invoice(HARBOUR, f"HF/{n}", "05/03/2025", 1000 * n, reverse_charge="Yes")
        for n in range(1, 4)
    ]
    screen.to_review(two_b=samples.to_bytes(samples.gstr_2b([*INVOICES, *freight], SAMPLE.notes)))
    screen.errors(8)
    button = screen.button("Leave out all 3")
    screen.button("Filter by status").click()
    screen.page.get_by_role("option", name="HSN missing").click()
    expect(screen.row("HF/1")).to_be_visible()
    expect(button).to_have_count(0)  # those only need their HSN
    screen.page.get_by_role("option", name="HSN missing").click()
    screen.page.get_by_role("option", name="Tax missing").click()
    screen.page.keyboard.press("Escape")
    expect(screen.page.locator("tbody tr:not(.gap)")).to_have_count(3)
    button.click()
    screen.sees("Leave out 3 invoices?")
    screen.button("Yes, leave them out").click()
    screen.message("3 invoices left out")
    screen.errors(5)
    expect(button).to_have_count(0)
    # No row has it any more, so the whole tab is shown again
    expect(screen.status("HF/1")).to_contain_text("Left out")
    screen.button("Undo").click()
    screen.errors(8)


def test_splitting_by_rates(screen):
    screen.to_review()
    screen.choose("BP/2", "Split by rates")
    box = screen.box
    lower, higher = (box.get_by_role("group", name=name) for name in ("Lower rate", "Higher rate"))
    table = box.get_by_role("table")
    expect(table).to_contain_text("Total in 2B10,000.00750.00750.00")
    screen.pick(lower.get_by_label("Lower rate"), "12%")
    screen.pick(higher.get_by_label("Higher rate"), "18%")
    expect(table).to_contain_text("12%5,000.00300.00300.0018%5,000.00450.00450.00")
    box.get_by_role("button", name="Split", exact=True).click()
    expect(box.get_by_text("HSN missing")).to_have_count(2)
    for item, hsn in ((lower, "4819"), (higher, "3919")):
        item.get_by_label("HSN/SAC").fill(hsn)
        item.get_by_label("HSN/SAC").blur()
        screen.pick(item.get_by_label("Category"), "Inputs")
    box.get_by_role("button", name="Split", exact=True).click()
    screen.message("BP/2 split into 2 rows. Saved to the master")
    expect(box).to_have_count(0)
    expect(screen.cell("BP/2", "Taxable Value")).to_have_value("5,000.00")
    expect(screen.cell("BP/2", "Tax Rate", 1)).to_have_value("18")
    screen.button("Undo").click()
    expect(screen.status("BP/2")).to_contain_text("HSN missing")


def test_pointing_at_a_status_closes_the_filter(screen):
    screen.to_review()
    options = screen.page.get_by_role("option")
    screen.button("Filter by status").click()
    options.filter(has_text="Unusual rate").click()
    expect(screen.page.locator("tbody tr:not(.gap)")).to_have_count(1)
    expect(options.first).to_be_visible()  # it stays, to tick more
    screen.status("BP/2").hover()
    expect(screen.page.locator(".pop")).to_contain_text("Unusual rate 15%")
    expect(options).to_have_count(0)
    # One click is enough too
    screen.page.mouse.move(1200, 60)
    screen.button("Filter by status").click()
    screen.status("BP/2").click()
    expect(screen.page.locator(".pop")).to_contain_text("Unusual rate 15%")
    expect(options).to_have_count(0)


def test_a_list_is_as_wide_as_what_is_in_it(screen):
    screen.to_review()
    pop = screen.page.locator(".pop")
    screen.status("NS/2207").click()
    assert pop.bounding_box()["width"] < 240  # a name and one button
    screen.page.keyboard.press("Escape")
    screen.status("BP/2").click()
    assert pop.bounding_box()["width"] == 440  # with its errors explained


def test_ticking_two_statuses_quickly(screen):
    screen.to_review()
    screen.page.route(
        "**/rows?*", lambda route: (screen.page.wait_for_timeout(400), route.continue_())
    )
    screen.button("Filter by status").click()
    options = screen.page.get_by_role("option")
    options.filter(has_text="Unusual rate").click()
    options.filter(has_text="Ready").click()
    expect(options.and_(screen.page.locator("[aria-selected=true]"))).to_have_count(2)
    expect(screen.page.locator("tbody tr:not(.gap)")).to_have_count(5)


def test_pointing_at_ready(screen):
    """It opens as an error does, and so does one that's left out."""
    screen.to_review()
    pop = screen.page.locator(".pop")
    screen.status("NS/2207").hover()
    pop.get_by_role("button", name="Leave out invoice").click()
    screen.message("NS/2207 left out")
    screen.status("NS/2207").hover()
    expect(pop.get_by_role("button", name="Bring back invoice")).to_be_visible()
    screen.page.mouse.move(1200, 60)
    expect(pop).to_have_count(0)
