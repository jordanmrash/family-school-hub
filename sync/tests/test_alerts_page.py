"""The alert banner, its two buttons and its switches, in a real browser."""

import json

import pytest
from playwright.sync_api import expect

import server
from store.local import Local
from tests.test_homework_page import day, hub, tab  # noqa: F401 (fixtures)
from tests.test_refresh_page import times_step
from tests.test_server import site  # noqa: F401 (a fixture)
from tests.test_setup_page import BEN, WEB, browser, home, press, section  # noqa: F401 (fixtures)

pytestmark = pytest.mark.skipif(not WEB.exists(), reason="the website isn't built")


@pytest.fixture
def school(hub):  # noqa: F811
    note = {
        "student": "ben",
        "summary": "The class is going to the museum.",
        "action": "Pay $12 for the museum trip.",
        "due": day(3),
        "from": "Ann Roe",
        "subject": "Museum",
        "received": f"{day(0)}T00:10:00-06:00",
        "threadId": "t",
        "mailbox": "m",
        "replied": False,
    }
    Local().write(
        "parents",
        "messages",
        {"a": note, "b": note | {"student": "both", "action": "Sign the permission slip.", "due": None}},
    )
    hub.saved |= {"gmail": "p", "gemini": "k"}
    hub.page.reload()
    return hub


def banner(page):
    return page.get_by_role("region", name="Alerts", exact=True)


def titles(page):
    return banner(page).get_by_role("listitem")


def test_the_banner_shows_every_kid_on_every_tab(school):
    page = school.page
    expect(titles(page)).to_have_count(4)
    expect(titles(page).nth(0)).to_contain_text("Due tomorrow")
    expect(titles(page).nth(0)).to_contain_text("Circles problem set")
    expect(titles(page).nth(2)).to_contain_text("Pay $12 for the museum trip")
    expect(titles(page).nth(2)).to_contain_text("Payment")
    expect(titles(page).nth(2)).to_contain_text("Ben")
    expect(titles(page).nth(3)).to_contain_text("No date given")
    for name in ("Homework", "Grades", "Communications"):
        tab(page, name)
        expect(banner(page)).to_be_visible()


def test_dismiss_and_remind_me_later(school):
    page = school.page
    page.get_by_role("button", name="Dismiss: Pay $12 for the museum trip.").click()
    expect(titles(page)).to_have_count(3)
    expect(banner(page).get_by_role("status")).to_contain_text("still under Communications")
    page.get_by_role("button", name="Remind me later: Sign the permission slip.").click()
    expect(banner(page).get_by_role("status")).to_contain_text("7 AM")
    expect(titles(page)).to_have_count(2)
    page.reload()
    expect(titles(page)).to_have_count(2)


def test_a_private_email_keeps_its_topic_to_itself(school):
    page = school.page
    Local().write(
        "parents",
        "messages",
        {
            "a": Local().get("parents", "messages", "a")
            | {"action": server.runner.WITHHELD_ACTION, "subject": "Evaluation results"}
        },
    )
    page.reload()
    row = titles(page).filter(has_text="Private email")
    expect(row).to_contain_text("Email from Ann Roe")
    expect(banner(page)).not_to_contain_text("Evaluation")
    row.get_by_role("button", name="Dismiss").click()
    expect(row).to_have_count(0)


def test_homework_marked_done_leaves_the_banner_at_once(school):
    page = school.page
    tab(page, "Homework")
    page.get_by_label("Done: Circles problem set").check()
    expect(titles(page)).to_have_count(3)
    page.get_by_label("Done: Circles problem set").uncheck()
    expect(titles(page)).to_have_count(4)
    page.get_by_role("button", name="Add homework").click()
    page.get_by_label("What is it?").fill("Poster")
    page.get_by_label("Due (optional)").fill(day(1))
    press(page, "Add")
    expect(titles(page)).to_have_count(4)  # the rest are behind a button
    press(page, "Show 1 more")
    expect(titles(page)).to_have_count(5)


def test_an_answer_that_fails_says_so(school, monkeypatch):
    monkeypatch.setitem(server.POSTS, "/api/alerts", lambda body: 1 / 0)
    school.page.get_by_role("button", name="Dismiss: Pay $12 for the museum trip.").click()
    expect(banner(school.page).get_by_role("alert")).to_contain_text("Something went wrong")
    expect(titles(school.page)).to_have_count(4)


def test_the_student_sees_only_their_homework(school):
    page = school.page
    press(page, "Student view")
    expect(titles(page)).to_have_count(1)
    expect(banner(page)).not_to_contain_text("Ava")  # it's their own page
    page.get_by_role("button", name="Dismiss: Circles problem set").click()
    expect(titles(page)).to_have_count(0)
    press(page, "Parent view")
    expect(titles(page)).to_have_count(4)


def test_turning_alerts_off_in_settings(school):
    page = school.page
    press(page, "Settings")
    box = section(page, "Alerts")
    box.get_by_label("Payments").uncheck()
    expect(
        page.get_by_role("button", name="Save", exact=True)
    ).to_be_enabled()  # it's also off while Settings loads, so wait for that
    box.get_by_label("Payments").check()
    expect(page.get_by_role("button", name="Save", exact=True)).to_be_disabled()  # back as it was
    box.get_by_label("Homework").uncheck()
    press(page, "Save")
    expect(titles(page)).to_have_count(2)
    assert school.settings()["alerts"]["homework"] is False
    press(page, "Settings")
    box.get_by_label("Show alerts").uncheck()
    expect(box.get_by_label("Payments")).to_be_disabled()
    press(page, "Save")
    expect(page.get_by_role("heading", name="Ava’s Hub")).to_be_visible()
    expect(banner(page)).to_have_count(0)


def test_setup_asks_about_alerts(home):  # noqa: F811
    page = home.page
    home.begin()
    times_step(page, BEN)
    press(page, "Continue")
    expect(page.get_by_role("heading", name="Alerts")).to_be_visible()
    for name in ("Show alerts", "Homework", "Payments", "Forms and permission slips", "Private emails", "Pop-ups"):
        expect(page.get_by_label(name)).to_be_checked()
    page.get_by_label("Pop-ups").uncheck()
    press(page, "Back")
    press(page, "Continue")
    press(page, "Finish")
    expect(page.get_by_text("Nothing has been read yet.")).to_be_visible()
    assert home.settings()["alerts"] == {
        "on": True,
        "homework": True,
        "payments": True,
        "forms": True,
        "private": True,
        "popups": False,
    }


@pytest.mark.parametrize("width", [320, 375, 768, 1280])
def test_the_banner_fits_every_screen(school, width):
    page = school.page
    long = "Pay for the three-day outdoor education trip and return the medical form " * 3
    Local().write(
        "parents", "messages", {"c": json.loads(json.dumps(Local().get("parents", "messages", "a"))) | {"action": long}}
    )
    page.set_viewport_size({"width": width, "height": 900})
    page.reload()
    expect(titles(page)).to_have_count(4)
    assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")


def test_four_alerts_leave_room_for_the_page(school):
    """With the setup list put away, a busy week still leaves the open tab's heading on the screen."""
    page = school.page
    page.set_viewport_size({"width": 1280, "height": 860})
    press(page, "Hide this")  # waits for the list to load
    expect(page.get_by_role("button", name="Hide this")).to_have_count(0)
    tab(page, "Homework")
    expect(titles(page)).to_have_count(4)
    assert banner(page).bounding_box()["height"] <= 240
    heading = page.get_by_role("main").get_by_role("heading", name="Homework").bounding_box()
    assert heading["y"] + heading["height"] < 600


def test_a_compact_alert_still_says_everything(school):
    row = titles(school.page).filter(has_text="Pay $12 for the museum trip.")
    for text in ("Ben", "Payment", "Email from Ann Roe: Museum"):
        expect(row).to_contain_text(text)
    expect(row.get_by_role("button")).to_have_count(2)
