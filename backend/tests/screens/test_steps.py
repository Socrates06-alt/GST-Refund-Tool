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


WATCH = """() => {
    window.blanks = 0;
    const look = () => {
        const pages = [...document.querySelectorAll("#app .page")];
        if (!pages.some((page) => page.offsetHeight && page.textContent.trim())) window.blanks++;
        requestAnimationFrame(look);
    };
    look();
}"""


def test_the_last_screen_stays_until_the_next_is_ready(screen):
    screen.to_review()
    page, leaving, held = screen.page, screen.page.locator(".leaving"), []
    page.evaluate(WATCH)
    page.route("**/api/**", lambda route: held.append(route))
    claim = page.url.split("/review")[0]

    def go(place):
        page.evaluate("(to) => { location.href = to; }", place)

    def answer_until(count):
        """Lets go on what was asked so far, and what's asked after it."""
        while held or leaving.count() != count:
            while held:
                held.pop(0).continue_()
            page.wait_for_timeout(20)

    client = claim.split("/claims")[0]
    for place in (f"{claim}/export", f"{claim}/files", f"{claim}/review", client):
        before = page.locator("#app .page").text_content()
        go(place)
        expect(leaving).to_have_attribute("inert", "")  # seen, but it can't be clicked any more
        expect(leaving).to_be_visible()
        assert leaving.text_content() == before
        answer_until(0)
    screen.title("Sample Footwear Exports")

    # Back to the same screen before the next one is ready
    go(f"{claim}/export")
    expect(leaving).to_have_count(1)
    page.go_back()
    expect(leaving).to_have_count(0)
    screen.title("Sample Footwear Exports")
    # And on to another one
    go(f"{claim}/export")
    go(f"{claim}/files")
    expect(leaving).to_have_count(1)
    answer_until(0)
    screen.title("March 2025")
    assert page.evaluate("window.blanks") == 0
