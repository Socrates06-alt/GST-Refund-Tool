"""Signing in, as on a new computer."""

import pytest
from playwright.sync_api import expect

from tests.conftest import EMAIL


@pytest.fixture
def cookie():
    return None


def test_the_first_time(screen):
    page = screen.page
    screen.sees("New password, for this tool")
    page.get_by_label("Email").fill("someone")
    page.get_by_label("New password, for this tool").fill("short")
    screen.button("Create account").click()
    screen.sees("Email invalid.")
    screen.sees("Password too short.")
    page.get_by_label("Email").fill(EMAIL)
    page.get_by_label("New password, for this tool").fill("a long password")
    screen.button("Create account").click()
    screen.title("Clients")
    screen.add_client()

    # Signed out elsewhere, it asks again, and goes on at the same place
    page.context.clear_cookies()
    screen.link("New claim").click()
    screen.button("Sign in").click()
    screen.sees("Wrong email or password.")
    page.get_by_label("Email").fill(EMAIL)
    page.get_by_label("Password", exact=True).fill("a long password")
    password = page.get_by_label("Password", exact=True)
    expect(password).to_have_attribute("type", "password")
    screen.button("Show it").click()
    expect(password).to_have_attribute("type", "text")
    expect(password).to_have_value("a long password")
    screen.button("Hide it").click()
    expect(password).to_have_attribute("type", "password")
    password.press("Enter")
    screen.title("New claim")

    screen.link("Clients").click()
    screen.button("Account").click()
    screen.sees(EMAIL)
    screen.page.locator(".pop > button").filter(has_text="Change password").click()
    screen.box.get_by_label("Password now").fill("wrong")
    screen.box.get_by_label("New password").fill("another password")
    screen.button("Change").click()
    screen.sees("Wrong password.")
    screen.box.get_by_label("Password now").fill("a long password")
    screen.button("Change").click()
    screen.message("Password changed")

    screen.button("Account").click()
    screen.page.locator(".pop > button").filter(has_text="Sign out").click()
    expect(screen.button("Sign in")).to_be_visible()
    page.reload()
    expect(screen.button("Sign in")).to_be_visible()

    # Someone else on this computer
    screen.button("Create account").click()
    page.get_by_label("Email").fill(EMAIL)
    page.get_by_label("New password, for this tool").fill("their password")
    screen.button("Create account").click()
    screen.sees("Already added.")
    page.get_by_label("Email").fill("other@example.com")
    screen.button("Create account").click()
    screen.title("Clients")
