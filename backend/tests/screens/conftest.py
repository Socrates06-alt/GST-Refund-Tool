"""The screens in a real browser, on a real server, with a worker beside it.

The browser is Chromium. Set CHROMIUM to its path, or run "playwright install chromium" once.
"""

import os
import re
import socket
import threading
import time
from datetime import datetime

import pytest
import uvicorn
from playwright.sync_api import Page, expect, sync_playwright

from app.web.app import make_app
from app.web.needs import COOKIE
from app.web.worker import do_next_job
from tests.conftest import signed_in_cookie
from tests.samples import workbooks as samples
from tests.web.test_full_claim import MASTER, OUTWARD, REGISTER, TWO_B

expect.set_options(timeout=5_000)


@pytest.fixture(scope="session")
def chromium():
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=os.environ.get("CHROMIUM"))
        yield browser
        browser.close()


@pytest.fixture
def address(saved, store, monkeypatch):
    monkeypatch.setattr("app.core.dates._now", lambda: datetime(2025, 6, 15, 10, 0))
    with socket.socket() as free:
        free.bind(("127.0.0.1", 0))
        port = free.getsockname()[1]
    settings = uvicorn.Config(make_app(saved, store, True), port=port, log_level="error")
    server = uvicorn.Server(settings)
    stop = threading.Event()

    def work():
        while not stop.is_set():
            if not do_next_job(saved, store):
                time.sleep(0.02)

    threads = [threading.Thread(target=server.run), threading.Thread(target=work)]
    for thread in threads:
        thread.start()
    while not server.started:
        time.sleep(0.02)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    stop.set()
    for thread in threads:
        thread.join()


@pytest.fixture
def new_user():
    """Whether the tour is shown. Most tests are of someone who skipped it."""
    return False


@pytest.fixture
def cookie(saved):
    """Most tests are of someone who's already signed in."""
    return signed_in_cookie(saved)


@pytest.fixture
def screen(chromium, address, new_user, cookie):
    page = chromium.new_page(viewport={"width": 1440, "height": 900})
    page.set_default_timeout(5_000)
    broken = []
    page.on("pageerror", lambda error: broken.append(str(error)))
    page.on("console", lambda said: said.type == "error" and broken.append(said.text))
    if not new_user:
        page.add_init_script("localStorage.setItem('tour', '{\"skipped\": true}')")
    if cookie:
        page.context.add_cookies([{"name": COOKIE, "value": cookie, "url": address}])
    page.goto(address)
    yield Screen(page, address)
    page.close()
    # The browser itself writes a line for every answer that isn't good, such as a missing name
    assert [text for text in broken if "Failed to load resource" not in text] == []


class Screen:
    """What a client does, in a few words."""

    def __init__(self, page: Page, address: str) -> None:
        self.page, self.address = page, address

    def button(self, name: str):
        return self.page.get_by_role("button", name=name, exact=True)

    def fold(self, name: str):
        """A line of the Export screen, with what it opens."""
        return self.page.get_by_role("group", name=name, exact=True)

    def unfold(self, name: str):
        self.fold(name).get_by_role("button").first.click()

    def step(self, name: str):
        """Files, Review or Export, at the top of a claim."""
        return self.page.locator(".steps a").filter(has_text=name)

    def link(self, name: str):
        return self.page.get_by_role("link", name=name, exact=True)

    def sees(self, text: str):
        expect(self.page.get_by_text(text).first).to_be_visible()

    def title(self, text: str, wait: int = 5):
        expect(self.page.get_by_role("heading", level=1)).to_have_text(text, timeout=wait * 1000)

    def message(self, text: str):
        expect(self.page.locator(".message")).to_have_text(text)

    def pick_file(self, button: str, name: str, content: bytes):
        with self.page.expect_file_chooser() as chooser:
            self.button(button).first.click()
        chooser.value.set_files({"name": name, "mimeType": "", "buffer": content})

    @property
    def box(self):
        """The pop-up an Add button opens."""
        return self.page.get_by_role("dialog").first

    def add_client(self):
        self.button("Add client").click()
        self.page.get_by_label("GST name").fill("Sample Footwear Exports")
        self.page.get_by_label("GSTIN", exact=True).fill(samples.CLIENT)
        self.button("Add").click()
        self.link("Open Sample Footwear Exports").click()
        self.title("Sample Footwear Exports")

    @property
    def tour(self):
        return self.page.get_by_role("region", name="Tour")

    def tours(self, *titles: str):
        """Goes through the tour, which has these and nothing else."""
        for n, title in enumerate(titles, 1):
            expect(self.tour.locator("strong")).to_have_text(title)
            expect(self.tour).to_contain_text(f"{n} of {len(titles)}")
            self.tour.get_by_role("button", name="Done" if n == len(titles) else "Next").click()
        expect(self.tour).to_have_count(0)

    def start_claim(self):
        self.link("New claim").click()
        self.title("New claim")

    def fill(
        self,
        two_b: bytes = TWO_B,
        register: bytes | None = REGISTER,
        outward: dict[str, bytes] = OUTWARD,
    ):
        self.pick_file("Upload files", "2b.xlsx", two_b)
        self.title("March 2025")
        self.page.get_by_label("This is the final 2B").check()
        files = ({"register.xlsx": register} if register else {}) | outward
        for name, content in files.items():
            self.pick_file("Upload files", name, content)
        expect(self.page.locator(".file.good")).to_have_count(len(files) + 1)
        self.page.get_by_label("These registers are for").check()
        self.button("Continue to review").click()
        self.title("Review March 2025", wait=30)  # filling a long 2B takes a slow computer a while

    def to_outward(self, **files):
        self.to_review(**files)
        self.side("Outward").click()
        expect(self.page.get_by_label("1A outward rows")).to_be_visible()

    def side(self, name: str):
        """Its button in the switch of the review."""
        sides = self.page.get_by_role("group", name="Side")
        return sides.get_by_role("button", name=re.compile(f"^{name}"))

    def to_review(self, **files):
        self.add_client()
        self.button("Master 0").click()
        self.pick_file("Upload master", "master.xlsx", MASTER)
        self.message("Master uploaded. Every row is ready")
        self.start_claim()
        self.fill(**files)

    def pick(self, dropdown, option: str):
        dropdown.click()
        self.page.get_by_role("option", name=option, exact=True).click()

    def wrong(self, file: str, error: str, line: str):
        """Opens what's wrong with a file, from its own place."""
        self.button(f"{file}, {error}").last.click()
        expect(self.page.locator(".pop")).to_contain_text(line)

    def pick_month(self, box, month: str):
        """`month` as March 2025, from the calendar of this box."""
        box.click()
        calendar = self.page.get_by_role("dialog", name="Calendar")
        calendar.get_by_label("pick another year").click()
        calendar.get_by_label(month.split()[1], exact=True).click()
        calendar.get_by_label(month, exact=True).click()
        expect(calendar).to_have_count(0)

    # --- The review sheet ---

    def row(self, number: str, place: int = 0):
        """The row with this invoice number."""
        box = self.page.locator(f'input[aria-label^="No."][aria-label$=" {number}"]')
        return self.page.locator("tbody tr").filter(has=box).nth(place)

    def cell(self, number: str, column: str, place: int = 0):
        return self.row(number, place).get_by_label(re.compile(f"^{re.escape(column)} for "))

    def type(self, number: str, column: str, typed: str, place: int = 0):
        cell = self.cell(number, column, place)
        if cell.get_attribute("role") == "combobox":
            self.pick(cell, typed)
        else:
            cell.fill(typed)
            cell.press("Enter")

    def status(self, number: str, place: int = 0):
        return self.row(number, place).locator("button.pill")

    def choose(self, number: str, choice: str, place: int = 0):
        self.status(number, place).click()
        name = re.compile(f"^{re.escape(choice)}$")
        error = self.page.locator(".pop > button").filter(
            has=self.page.locator("strong").filter(has_text=name)
        )
        button = self.page.locator(".picks button").filter(has_text=name)
        error.or_(button).first.click()

    def errors(self, count: int):
        """The number on the Errors button, once it's this."""
        expect(self.page.get_by_role("group", name="Show rows")).to_contain_text(f"Errors {count}")
