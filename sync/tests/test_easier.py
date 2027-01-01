"""What a parent sees when something is missing or wrong, in a real browser."""

import json
import re

import pytest
from playwright.sync_api import expect

from store.local import Local
from tests.test_server import site  # noqa: F401 (a fixture)
from tests.test_setup_page import AVA, BEN, WEB, browser, family_step, gmail_step, home, press, section, settled  # noqa: F401 (fixtures)

pytestmark = pytest.mark.skipif(not WEB.exists(), reason="the website isn't built")
STAMP = "2026-12-13T18:30:00-06:00"


def failed(source, text, *kids):
    for kid in kids:
        Local().write(
            kid,
            "meta",
            {
                "sync_status": {
                    "sources": {source: {"lastAttempt": STAMP, "lastSuccess": None, "error": text, "stale": True}}
                }
            },
        )


def test_a_forgotten_skyward_password_does_not_stop_setup(home):
    page = home.page
    home.begin()
    family_step(page, AVA)
    gmail_step(page)
    press(page, "Continue")
    expect(page.get_by_role("button", name="Continue", exact=True)).to_be_disabled()
    press(page, "Skip for now")
    expect(page.get_by_role("heading", name="Google Calendar")).to_be_visible()
    press(page, "Skip")
    press(page, "Continue")
    press(page, "Finish")
    expect(page.get_by_text("Nothing has been read yet.")).to_be_visible()
    assert "skyward-ava" not in home.saved and home.settings()["gmail"] == "pat.doe@example.com"


def test_skip_is_only_offered_while_skyward_is_missing(home):
    page = home.page
    home.begin()
    family_step(page, AVA)
    gmail_step(page)
    press(page, "Continue")
    page.get_by_label("Skyward username").fill("ava")
    page.get_by_label("Skyward password").fill("pretend")
    press(page, "Connect Skyward")
    expect(page.get_by_role("button", name="Continue", exact=True)).to_be_enabled()
    expect(page.get_by_role("button", name="Skip for now")).to_have_count(0)


def test_other_settings_can_be_saved_while_skyward_is_missing(settled):
    page = settled.page
    settled.saved.pop("skyward-ava", None)
    page.reload()
    page.get_by_role("button", name="Settings", exact=True).click()
    page.get_by_label("Parents’ first names").fill("Pat, Robin")
    expect(page.get_by_role("button", name="Save", exact=True)).to_be_enabled()
    press(page, "Save")
    expect(page.get_by_role("heading", name="Settings")).to_have_count(0)
    assert settled.settings()["parents"] == ["Pat", "Robin"]


def test_a_second_parent_who_forwards_email_can_be_added(settled):
    page = settled.page
    page.reload()
    page.get_by_role("button", name="Settings", exact=True).click()
    box = section(page, "Gmail").get_by_label(re.compile("forward", re.I))
    box.fill("Kim.Doe@example.com, other@example.com")
    press(page, "Save")
    expect(page.get_by_role("heading", name="Settings")).to_have_count(0)
    assert [f.lower() for f in settled.settings()["forwarders"]] == ["kim.doe@example.com", "other@example.com"]
    page.get_by_role("button", name="Settings", exact=True).click()
    expect(section(page, "Gmail").get_by_label(re.compile("forward", re.I))).to_have_value(
        re.compile("kim.doe@example.com, other@example.com", re.I)
    )
    section(page, "Gmail").get_by_label(re.compile("forward", re.I)).fill("")
    press(page, "Save")
    expect(page.get_by_role("heading", name="Settings")).to_have_count(0)
    assert settled.settings()["forwarders"] == []


def test_a_mistyped_forwarding_address_is_explained_and_not_lost(settled):
    page = settled.page
    page.reload()
    page.get_by_role("button", name="Settings", exact=True).click()
    box = section(page, "Gmail").get_by_label(re.compile("forward", re.I))
    box.fill("kim at example")
    press(page, "Save")
    expect(page.get_by_role("alert").first).to_be_visible()
    expect(box).to_have_value("kim at example")


def test_the_page_says_what_is_wrong_and_opens_settings(settled):
    text = "The saved password was rejected twice. Enter it again in Settings"
    failed("skyward", text, "ava")
    page = settled.page
    page.reload()
    note = page.get_by_role("region", name="Needs attention")
    expect(note.get_by_text(text)).to_be_visible()
    expect(note.get_by_text("skyward", exact=True)).to_have_count(0)  # the app's own name for it
    note.get_by_role("button", name="Open Settings").click()
    expect(page.get_by_role("heading", name="Settings")).to_be_visible()


def test_nothing_is_flagged_when_all_is_well(settled):
    settled.page.reload()
    expect(settled.page.get_by_role("button", name="Settings", exact=True)).to_be_visible()
    expect(settled.page.get_by_role("region", name="Needs attention")).to_have_count(0)


def test_a_family_still_waiting_for_its_first_emails_is_told_so(settled):
    page = settled.page
    page.reload()
    expect(page.get_by_text(re.compile("Ben’s grades.*PowerSchool"))).to_be_visible()


def test_each_school_email_has_a_button_to_the_right_site(settled):
    page = settled.page
    page.reload()
    page.get_by_text("PowerSchool: grades, assignments and attendance").click()
    link = page.get_by_role("link", name="Open PowerSchool")
    expect(link).to_be_visible()
    assert (
        link.get_attribute("href") == "https://op97.powerschool.com/public/home.html"
        and link.get_attribute("target") == "_blank"
    )


def test_a_chosen_canvas_is_not_skipped_along_with_skyward(home):
    page = home.page
    home.begin()
    family_step(page, AVA, BEN)
    gmail_step(page)
    press(page, "Continue")
    expect(page.get_by_role("button", name="Skip for now")).to_be_visible()
    page.get_by_label("Show Ben’s upcoming work from Canvas").check()
    expect(page.get_by_role("button", name="Skip for now")).to_have_count(0)
    page.get_by_label("Show Ben’s upcoming work from Canvas").uncheck()
    expect(page.get_by_role("button", name="Skip for now")).to_be_visible()


def test_a_forgotten_skyward_password_has_a_way_out(home):
    page = home.page
    home.begin()
    family_step(page, AVA)
    gmail_step(page)
    press(page, "Continue")
    assert (
        page.get_by_role("link", name="Forgot the username or password?")
        .get_attribute("href")
        .endswith("/skyportforgot.w")
    )


def test_the_dashboard_leaves_no_gap_when_all_is_well(settled):
    for kid in ("ava", "ben"):
        Local().write(
            kid,
            "meta",
            {"current_state": {"profile": {"name": kid.title(), "source": "Skyward"}, "courses": [], "attendance": []}},
        )
    page = settled.page
    page.route("**/api/data", lambda route: route.fulfill(json=route.fetch().json() | {"problems": [], "waiting": []}))
    page.reload()
    page.get_by_text("Course Snapshot").wait_for()
    assert (
        page.evaluate(
            """[...document.querySelectorAll("#root div")].filter(d => !d.children.length && !d.textContent && parseFloat(getComputedStyle(d).paddingTop) > 0 && d.offsetHeight > 0).length"""
        )
        == 0
    )


def test_settings_from_an_older_version_still_open(settled):
    path = settled.home / "family.json"
    old = json.loads(path.read_text(encoding="utf-8"))
    del old["forwarders"]
    path.write_text(json.dumps(old), encoding="utf-8")
    page = settled.page
    page.reload()
    page.get_by_role("button", name="Settings", exact=True).click()
    expect(section(page, "Gmail").get_by_label(re.compile("forward", re.I))).to_have_value("")
