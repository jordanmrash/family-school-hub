"""The Refresh button in the menu, and choosing when to update, in a real browser."""

import re

import pytest
from playwright.sync_api import expect

import server
from store.local import Local
from tests.test_homework_page import hub, tab  # noqa: F401 (fixtures)
from tests.test_server import site  # noqa: F401 (a fixture)
from tests.test_setup_page import AVA, BEN, WEB, browser, family_step, gmail_step, home, press, section  # noqa: F401 (fixtures)

pytestmark = pytest.mark.skipif(not WEB.exists(), reason="the website isn't built")


def refresh(page):
    return page.get_by_role("banner").get_by_role("button", name=re.compile("^(Refresh|Updating)"))


@pytest.fixture
def running(monkeypatch):
    """Whether an update is running, set by the test."""
    state = {"on": False}
    monkeypatch.setattr(server.updater, "running", lambda: state["on"])
    return state


def test_refresh_is_in_the_menu_and_says_when_it_last_updated(hub, running):  # noqa: F811
    page, before = hub.page, len(hub.updates)
    expect(page.get_by_role("button", name="Refresh")).to_have_count(1)
    expect(page.get_by_role("banner").get_by_text(re.compile(r"Updated today, \d+:\d\d [AP]M"))).to_be_visible()
    for name in ("Homework", "Calendar", "Snapshot"):
        tab(page, name)
        expect(refresh(page)).to_be_enabled()
    page.mouse.wheel(0, 2000)
    expect(refresh(page)).to_be_in_viewport()
    running["on"] = True
    with page.expect_response("**/api/update"):  # the button changes at once, before the server has heard
        refresh(page).click()
        expect(refresh(page)).to_have_text("Updating…")
    expect(refresh(page)).to_be_disabled()
    assert len(hub.updates) == before + 1
    running["on"] = False
    expect(refresh(page)).to_have_text("Refresh", timeout=8000)
    expect(refresh(page)).to_be_enabled()


def test_the_menu_counts_emails_while_they_are_summarized(hub, running):  # noqa: F811
    saved = hub.settings() | {"summaries": True, "summarizer": "builtin"}
    server.household.save(saved, hub.home / "family.json")
    Local().write("parents", "meta", {"summary_progress": {"done": 3, "total": 12}})
    running["on"] = True
    hub.page.reload()
    expect(hub.page.get_by_role("banner").get_by_text("Summarizing teacher emails: 3 of 12")).to_be_visible()
    expect(refresh(hub.page)).to_have_text("Updating…")


def test_a_refresh_that_could_not_start_says_so(hub, monkeypatch):  # noqa: F811
    def broken(body):
        raise OSError("no")

    monkeypatch.setitem(server.POSTS, "/api/update", broken)
    refresh(hub.page).click()
    expect(hub.page.get_by_role("alert")).to_contain_text("Something went wrong")
    expect(refresh(hub.page)).to_be_enabled()


@pytest.mark.parametrize("width", [320, 375, 640, 768, 1100, 1280, 1600])
def test_the_menu_fits_every_screen(hub, width):  # noqa: F811
    page = hub.page
    page.get_by_role("button", name="Hide this").click()  # a new family's checklist sits above the menu
    page.set_viewport_size({"width": width, "height": 900})
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
    expect(refresh(page)).to_be_in_viewport(ratio=1)
    expect(page.get_by_role("heading", name="Ava’s Hub")).to_be_visible()
    assert page.evaluate(
        "(() => { const h = document.querySelector('header h1'); return h.scrollWidth <= h.clientWidth + 1; })()"
    ), "the name is cut off"
    assert refresh(page).bounding_box()["height"] >= 36
    assert page.get_by_role("banner").bounding_box()["height"] <= 150


def times_step(page, *kids):
    family_step(page, *kids)
    gmail_step(page)
    press(page, "Continue")
    press(page, "Continue")
    press(page, "Skip")
    expect(page.get_by_role("heading", name="When to update")).to_be_visible()


def test_setup_asks_how_often_and_when(home):  # noqa: F811
    page = home.page
    home.begin()
    times_step(page, BEN)
    expect(page.get_by_label("How often to update")).to_have_value("2")
    expect(page.get_by_label("Update 1")).to_have_value("08:00")
    expect(page.get_by_label("Update 2")).to_have_value("18:00")
    page.get_by_label("How often to update").select_option(label="3 times a day")
    expect(page.get_by_label("Update 3")).to_be_visible()
    page.get_by_label("Update 1").select_option(label="6:30 AM")
    page.get_by_label("Update 2").select_option(label="7 AM")
    expect(page.get_by_role("alert")).to_contain_text("2 hours")
    expect(page.get_by_role("button", name="Continue")).to_be_disabled()
    page.get_by_label("Update 2").select_option(label="3:30 PM")
    page.get_by_label("Update 3").select_option(label="9 PM")
    expect(page.get_by_role("alert")).to_have_count(0)
    press(page, "Back")
    press(page, "Skip")
    expect(page.get_by_label("Update 2")).to_have_value("15:30")  # kept when going back
    press(page, "Continue")
    press(page, "Finish")
    expect(page.get_by_text("Nothing has been read yet.")).to_be_visible()
    assert home.settings()["updates"] == ["06:30", "15:30", "21:00"] and home.settings()["familyCalendar"] is False


def test_setup_can_leave_updating_to_the_family(home):  # noqa: F811
    home.begin()
    times_step(home.page, BEN)
    home.page.get_by_label("How often to update").select_option(label="Only when I press Refresh")
    expect(home.page.get_by_label("Update 1")).to_have_count(0)
    press(home.page, "Continue")
    press(home.page, "Finish")
    expect(home.page.get_by_text("Nothing has been read yet.")).to_be_visible()
    assert home.settings()["updates"] == "manual"


def test_a_connected_calendar_survives_the_last_step(home):  # noqa: F811
    page = home.page
    home.begin()
    family_step(page, BEN)
    gmail_step(page)
    press(page, "Continue")
    press(page, "Continue")
    page.get_by_label("Secret address in iCal format").fill("https://calendar.google.com/pretend")
    press(page, "Connect calendar")
    press(page, "Continue")
    press(page, "Continue")
    press(page, "Finish")
    expect(page.get_by_text("Nothing has been read yet.")).to_be_visible()
    assert home.settings()["familyCalendar"] is True and home.settings()["updates"] == "twice"


def test_own_times_from_the_top_bar_to_settings_and_back(hub):  # noqa: F811
    page = hub.page
    hub.saved |= {"gmail": "p", "gemini": "k"}
    page.reload()
    page.get_by_label("How often to update").select_option(label="Choose other times…")
    box = section(page, "When to update")
    expect(box).to_be_in_viewport()
    box.get_by_label("How often to update").select_option(label="Once a day")
    expect(box.get_by_label("Update 1")).to_have_value("18:00")
    box.get_by_label("Update 1").select_option(label="3:30 PM")
    expect(box.get_by_text("Updates daily around 3:30 PM")).to_be_visible()
    press(page, "Save")
    bar = page.get_by_label("How often to update")
    expect(bar.locator("option:checked")).to_have_text("Every day at 3:30 PM")
    expect(page.get_by_role("contentinfo")).to_contain_text("Updates daily around 3:30 PM")
    assert hub.settings()["updates"] == ["15:30"]
    bar.select_option(label="Twice a day, at 8 AM and 6 PM")
    expect(page.get_by_role("contentinfo")).to_contain_text("8 AM and 6 PM")
    assert hub.settings()["updates"] == "twice"


def test_settings_cannot_save_times_that_are_too_close(hub):  # noqa: F811
    page = hub.page
    press(page, "Settings")
    box = section(page, "When to update")
    box.get_by_label("Update 2").select_option(label="9 AM")
    expect(box.get_by_role("alert")).to_contain_text("2 hours")
    expect(page.get_by_role("button", name="Save", exact=True)).to_be_disabled()
    box.get_by_label("Update 2").select_option(label="6 PM")
    expect(page.get_by_text("Nothing to save.")).to_be_visible()


def test_a_student_can_refresh_but_not_choose_times(hub, running):  # noqa: F811
    page, before = hub.page, len(hub.updates)
    page.get_by_role("button", name="Student view").click()
    expect(page.get_by_role("button", name="Parent view")).to_be_visible()
    expect(page.get_by_label("How often to update")).to_have_count(0)
    with page.expect_response("**/api/update"):
        refresh(page).click()
    assert len(hub.updates) == before + 1
