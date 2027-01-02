"""The suggested categories of the inward side, used as a client would."""

from dataclasses import replace

from playwright.sync_api import expect

from tests.inward.review import BLUEFERN, INVOICES, SAMPLE
from tests.inward.test_suggestions import AGAIN, BOUGHT, GLUE, MACHINE, OTHER
from tests.samples import workbooks as samples

TWO_B = samples.to_bytes(samples.gstr_2b([*INVOICES, MACHINE, GLUE, AGAIN, OTHER], SAMPLE.notes))
REGISTER = samples.to_bytes(samples.register([*SAMPLE.items, *BOUGHT]))


def test_suggested_categories(screen):
    screen.to_review(two_b=TWO_B, register=REGISTER)
    screen.errors(9)
    screen.button("Suggestions").click()
    expect(screen.page.locator("dialog h2")).to_have_text("Suggestions")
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
    screen.button("Suggestions").click()
    lines = """(cell, word) => {
        const text = document.createTreeWalker(cell, NodeFilter.SHOW_TEXT).nextNode();
        const range = document.createRange();
        range.setStart(text, text.data.indexOf(word));
        range.setEnd(text, text.data.indexOf(word) + word.length);
        return range.getClientRects().length;
    }"""
    name = screen.page.locator("dialog .offer th", has_text=word).first
    assert name.evaluate(lines, word) == 1
