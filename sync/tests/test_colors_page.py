"""Choosing the page's colors in Settings, in a real browser."""

import pytest
from playwright.sync_api import expect

from tests.test_homework_page import hub  # noqa: F401 (a fixture)
from tests.test_server import site  # noqa: F401 (a fixture)
from tests.test_setup_page import WEB, browser, home, press, section  # noqa: F401 (fixtures)

pytestmark = pytest.mark.skipif(not WEB.exists(), reason="the website isn't built")


def theme(page):
    return page.evaluate("document.documentElement.dataset.theme")


def test_colors_are_chosen_in_settings_and_kept(hub):  # noqa: F811
    page = hub.page
    press(page, "Settings")
    colors = section(page, "Colors")
    expect(colors.get_by_label("Lumina Glass")).to_be_checked()
    colors.get_by_label("Midnight Studio").check()
    assert theme(page) == "midnight"  # right away, without Save
    expect(page.get_by_text("Still to connect")).to_be_visible()  # Settings has finished loading
    expect(page.get_by_role("button", name="Save", exact=True)).to_be_disabled()
    press(page, "Close")  # closes without asking about unsaved changes
    expect(page.get_by_role("heading", name="Ava’s Hub")).to_be_visible()
    page.reload()
    expect(page.get_by_role("heading", name="Ava’s Hub")).to_be_visible()
    assert theme(page) == "midnight"


def test_the_top_bar_has_no_colors(hub):  # noqa: F811
    expect(hub.page.get_by_role("heading", name="Ava’s Hub")).to_be_visible()
    expect(hub.page.get_by_text("Midnight Studio")).to_have_count(0)
