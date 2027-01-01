"""Files, Review and Export open at any time, whatever is uploaded."""

from playwright.sync_api import expect

from tests.screens.test_screens import GSTR_1
from tests.web.test_full_claim import TWO_B


def test_before_anything_is_uploaded(screen):
    screen.add_client()
    screen.start_claim()
    for step in ("Review", "Export"):
        screen.step(step).click()
        screen.title(step)
        screen.sees(f"Nothing to {step.lower()} yet")
        screen.sees("Upload the files first")
    screen.step("Files").click()
    screen.title("New claim")
    screen.step("Review").click()
    screen.link("Go to files").click()
    screen.title("New claim")
    screen.link("Sample Footwear Exports").click()
    expect(screen.link("Continue New claim")).to_have_count(0)  # only looking made nothing


def test_while_the_files_are_not_finished(screen):
    screen.add_client()
    screen.start_claim()
    screen.pick_file("Upload files", "2b.xlsx", TWO_B)
    screen.title("March 2025")
    screen.step("Export").click()
    screen.title("Export March 2025")
    screen.sees("Finish the files first")
    screen.step("Files").click()
    screen.page.get_by_label("This is the final 2B").check()
    screen.pick_file("Upload files", "r1.json", GSTR_1)
    expect(screen.button("Continue to review")).to_be_enabled()
    screen.step("Export").click()  # 1A is filled on the way
    expect(screen.page.get_by_label("Summary")).to_be_visible(timeout=30000)
    expect(screen.button("Create JSON")).to_be_disabled()
    screen.step("Review").click()
    screen.title("Review March 2025")
    screen.step("Export").click()
    screen.title("Export March 2025")
