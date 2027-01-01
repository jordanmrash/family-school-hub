"""Setup and Settings in a real browser, against the app's own server with pretend outside services.

Needs Chrome and a built website (npm --prefix frontend run build), and is skipped without them.
"""

import copy
import json
import re

import pytest
from playwright.sync_api import Error as PlaywrightError
from playwright.sync_api import expect, sync_playwright

import household
import server
from tests.test_household import FAMILY
from tests.test_server import site  # noqa: F401 (a fixture)

WEB, SOURCE = server.ROOT / "web" / "index.html", server.ROOT / "frontend" / "src"
SCHOOL = re.compile("^School")
LETTERS = "abcd efgh ijkl mnop"
PATIENCE = 15_000  # milliseconds: GitHub's computers can be much slower than a desk's
expect.set_options(timeout=PATIENCE)
AVA, BEN = FAMILY["students"][0], FAMILY["students"][1]
pytestmark = pytest.mark.skipif(not WEB.exists(), reason="the website isn't built")


@pytest.fixture(scope="module")
def browser():
    newest = max((p.stat().st_mtime for p in SOURCE.rglob("*") if p.is_file()), default=0)
    assert WEB.stat().st_mtime >= newest, "The website is older than its source. Run: npm --prefix frontend run build"
    with sync_playwright() as p:
        try:
            chrome = p.chromium.launch(channel="chrome")
        except PlaywrightError:
            pytest.skip("needs Google Chrome")
        yield chrome
        chrome.close()


@pytest.fixture
def home(site, monkeypatch, browser, tmp_path):  # noqa: F811
    """The app, with outside services that accept anything, and a page that fails the test on any error."""

    class Box:
        def __init__(self, address, password):
            site.tried = getattr(site, "tried", []) + [(address, password)]
            if address.startswith("wrong"):
                raise server.gmail.GmailRejected("no")

        def close(self):
            pass

    monkeypatch.setattr(server.Handler, "web", WEB.parent)
    monkeypatch.setattr(server.gmail, "Mailbox", Box)
    monkeypatch.setattr(server.skyward, "check", lambda cred, name: None)
    monkeypatch.setattr(server.canvas, "check", lambda address: address)
    monkeypatch.setattr(server.canvas, "fetch", lambda address: "")
    monkeypatch.setattr(server.canvas, "work", lambda text, today: [])
    monkeypatch.setattr(server.family, "check", lambda address: address)
    monkeypatch.setattr(server.family, "fetch", lambda address: "")
    monkeypatch.setattr(server.family, "events", lambda text, today: [])
    monkeypatch.setattr(server.runner, "check_key", lambda key: None)
    monkeypatch.setattr(server.builtin, "check", lambda: None)
    context = browser.new_context(viewport={"width": 1100, "height": 900}, reduced_motion="reduce")
    context.route(lambda url: not url.startswith(site.base), lambda route: route.abort())
    page = context.new_page()
    page.set_default_timeout(PATIENCE)
    problems = []
    page.on("pageerror", lambda e: problems.append(str(e)))
    site.page = page
    site.settings = lambda: json.loads((site.home / "family.json").read_text())
    site.begin = lambda: page.goto(site.base)
    yield site
    context.close()
    assert not problems


def press(page, name):
    page.get_by_role("button", name=name, exact=True).click()


def fill_kid(page, kid, number=1):
    box = page.get_by_role("group", name=f"Kid {number}")
    box.get_by_label("First name at school").fill(kid["firstName"])
    box.get_by_label("Last name").fill(kid["lastName"])
    box.get_by_label("Nickname").fill(kid["nickname"])
    box.get_by_label("Grade").select_option(str(kid["grade"]))
    box.get_by_role("combobox", name=SCHOOL).select_option(kid["school"])


def family_step(page, *kids):
    expect(page.get_by_role("heading", name="Your family")).to_be_visible()
    page.get_by_label("Parents’ first names").fill("Pat, Kim")
    page.get_by_label("How many kids?").select_option(str(len(kids)))
    for i, kid in enumerate(kids, 1):
        fill_kid(page, kid, i)
    press(page, "Continue")


def gmail_step(page, address="Pat.Doe@example.com", password=LETTERS):
    page.get_by_label("Gmail address").fill(address)
    press(page, "Continue")
    expect(page.get_by_text("Turn on 2-Step Verification")).to_be_visible()
    press(page, "It’s on")
    page.get_by_label("App password").fill(password)
    press(page, "Connect Gmail")


def one_way_forward(page):
    """Never two Back or two Continue buttons at once."""
    for name in ("Back", "Continue"):
        assert page.get_by_role("button", name=name, exact=True).count() <= 1, f"two {name} buttons"


def test_a_skyward_family_from_start_to_finish(home):
    page = home.page
    home.begin()
    expect(page.get_by_text("Step 1 of 5")).to_be_visible()  # no school yet, so no school sites
    family_step(page, AVA)
    expect(page.get_by_text("Step 2 of 6")).to_be_visible()
    one_way_forward(page)
    gmail_step(page)
    expect(page.get_by_text("Connected to pat.doe@example.com")).to_be_visible()
    one_way_forward(page)
    press(page, "Continue")
    expect(page.get_by_role("heading", name="Connect school sites")).to_be_visible()
    expect(page.get_by_label("Skyward username")).to_be_visible()
    expect(page.get_by_text("Canvas")).to_have_count(0)
    expect(page.get_by_role("button", name="Continue")).to_be_disabled()
    page.get_by_label("Skyward username").fill("ava")
    page.get_by_label("Skyward password").fill("pretend")
    press(page, "Connect Skyward")
    press(page, "Continue")
    expect(page.get_by_role("heading", name="Google Calendar")).to_be_visible()
    expect(page.get_by_role("button", name="Finish")).to_have_count(0)
    press(page, "Skip")
    expect(page.get_by_role("heading", name="When to update")).to_be_visible()
    expect(page.get_by_text("Step 5 of 6")).to_be_visible()
    one_way_forward(page)
    press(page, "Continue")
    press(page, "Finish")
    expect(page.get_by_text("Nothing has been read yet.")).to_be_visible()
    saved = home.settings()
    assert (
        saved["parents"] == ["Pat", "Kim"]
        and saved["gmail"] == "pat.doe@example.com"
        and saved["familyCalendar"] is False
    )
    assert (saved["summaries"], saved["summarizer"]) == (True, "builtin")  # no question asked
    assert home.updates and set(home.saved) == {"gmail", "skyward-ava"}


def test_a_district_97_family_can_leave_canvas_for_later(home):
    page = home.page
    home.begin()
    family_step(page, BEN)
    gmail_step(page)
    press(page, "Continue")
    expect(page.get_by_text("upcoming work from Canvas")).to_be_visible()
    expect(page.get_by_text("Skyward")).to_have_count(0)
    page.get_by_text("Show Ben’s upcoming work from Canvas").click()
    expect(page.get_by_role("button", name="Continue")).to_be_disabled()
    page.get_by_text("Show Ben’s upcoming work from Canvas").click()
    press(page, "Continue")
    page.get_by_label("Secret address in iCal format").fill("https://calendar.google.com/pretend")
    press(page, "Connect calendar")
    expect(page.get_by_role("button", name="Skip")).to_have_count(0)
    press(page, "Continue")
    press(page, "Continue")
    press(page, "Finish")
    expect(page.get_by_text("Nothing has been read yet.")).to_be_visible()
    assert home.settings()["familyCalendar"] is True and home.settings()["students"][0]["nickname"] == "Ben"


def test_a_copy_without_the_built_in_ai_starts_without_summaries(home, monkeypatch):
    def none():
        raise server.runner.ModelUnavailable("no")

    monkeypatch.setattr(server.builtin, "check", none)
    home.begin()
    family_step(home.page, BEN)
    gmail_step(home.page)
    press(home.page, "Continue")
    press(home.page, "Continue")
    press(home.page, "Skip")
    press(home.page, "Continue")
    press(home.page, "Finish")
    expect(home.page.get_by_text("Nothing has been read yet.")).to_be_visible()
    assert home.settings()["summaries"] is False


def test_going_back_in_setup_keeps_what_was_typed(home):
    page = home.page
    home.begin()
    family_step(page, AVA, BEN)
    page.get_by_label("Gmail address").fill("pat.doe@example.com")
    press(page, "Continue")
    one_way_forward(page)
    press(page, "Back")
    expect(page.get_by_label("Gmail address")).to_have_value("pat.doe@example.com")
    one_way_forward(page)
    press(page, "Back")
    expect(page.get_by_label("Parents’ first names")).to_have_value("Pat, Kim")
    expect(page.get_by_role("group", name="Kid 2").get_by_label("Nickname")).to_have_value("Ben")


def test_gmail_mistakes_are_explained(home):
    page = home.page
    home.begin()
    family_step(page, BEN)
    gmail_step(page, password="MyNormalPassword1!")
    expect(page.get_by_role("alert")).to_contain_text("isn’t an app password")
    assert not getattr(home, "tried", [])  # never sent to Google
    press(page, "Back")
    press(page, "Back")
    gmail_step(page, address="wrong@example.com")
    expect(page.get_by_role("alert")).to_contain_text("Google didn’t accept that")
    assert not home.saved


@pytest.fixture
def settled(home):
    """A family that is already set up, with a setting no page shows, looking at Settings."""
    kids = copy.deepcopy(FAMILY["students"][:2])
    household.save(
        FAMILY
        | {
            "gmail": "pat.doe@example.com",
            "students": kids,
            "summarizer": "builtin",
            "familyCalendar": False,
            "updates": "daily",
            "forwarders": ["kim@example.com"],
            "checklist": {"done": ["classroom"], "hidden": False},
        },
        home.home / "family.json",
    )
    home.saved |= {"gmail": "p", "skyward-ava": "s"}
    home.begin()
    press(home.page, "Settings")
    expect(home.page.get_by_role("heading", name="Settings", exact=True)).to_be_visible()
    return home


def section(page, title):
    return page.get_by_role("region", name=title, exact=True)


def test_settings_shows_everything_at_once(settled):
    page, before = settled.page, settled.settings()
    for title in (
        "Your family",
        "Gmail",
        "School sites",
        "Google Calendar",
        "Teacher email summaries",
        "When to update",
        "Alerts",
        "Remove this app",
    ):
        expect(section(page, title)).to_be_visible()
    expect(section(page, "Gmail").get_by_text("Connected to pat.doe@example.com")).to_be_visible()
    expect(section(page, "School sites").get_by_text("Ava’s Skyward is connected")).to_be_visible()
    expect(section(page, "Teacher email summaries").get_by_label("Built in")).to_be_checked()
    expect(page.get_by_role("button", name="Save")).to_be_disabled()
    press(page, "Close")
    expect(page.get_by_text("Nothing has been read yet.")).to_be_visible()
    assert settled.settings() == before and not settled.updates


def test_a_change_is_saved_and_hidden_settings_survive(settled):
    page, before = settled.page, settled.settings()
    section(page, "When to update").get_by_label("How often to update").select_option(label="5 times a day")
    page.get_by_role("group", name="Kid 1").get_by_label("Grade").select_option("11")
    press(page, "Save")
    expect(page.get_by_text("Nothing has been read yet.")).to_be_visible()
    after = settled.settings()
    assert after["updates"] == "often" and after["students"][0]["grade"] == 11
    assert (
        after["forwarders"] == ["kim@example.com"]
        and after["checklist"] == before["checklist"]
        and after["summarizer"] == "builtin"
    )


def test_unsaved_changes_are_not_lost_by_accident(settled):
    page, before = settled.page, settled.settings()
    page.get_by_label("Parents’ first names").fill("Pat")
    press(page, "Close")
    expect(page.get_by_text("You have changes that aren’t saved.")).to_be_visible()
    press(page, "Keep editing")
    expect(page.get_by_label("Parents’ first names")).to_have_value("Pat")
    press(page, "Close")
    press(page, "Close without saving")
    expect(page.get_by_text("Nothing has been read yet.")).to_be_visible()
    assert settled.settings() == before


def test_a_new_school_shows_what_it_needs(settled):
    page = settled.page
    page.get_by_role("group", name="Kid 2").get_by_role("combobox", name=SCHOOL).select_option("oprfhs")
    expect(page.get_by_text("Still to connect: Ben’s Skyward. You can save now and do it later.")).to_be_visible()
    expect(page.get_by_role("button", name="Save")).to_be_enabled()
    section(page, "School sites").get_by_label("Skyward username").fill("ben")
    section(page, "School sites").get_by_label("Skyward password").fill("pretend")
    press(page, "Connect Skyward")
    press(page, "Save")
    expect(page.get_by_text("Nothing has been read yet.")).to_be_visible()
    assert settled.settings()["students"][1]["school"] == "oprfhs" and "skyward-ben" in settled.saved


def test_choosing_gemini_needs_a_key_and_agreement(settled):
    page, summaries = settled.page, section(settled.page, "Teacher email summaries")
    summaries.get_by_label("Google Gemini").check()
    expect(page.get_by_text("Still to connect: Gemini")).to_be_visible()
    summaries.get_by_label("Gemini API key").fill("pretend-key")
    expect(summaries.get_by_role("button", name="Connect Gemini")).to_be_disabled()
    summaries.get_by_label("I understand").check()
    press(page, "Connect Gemini")
    press(page, "Save")
    expect(page.get_by_text("Nothing has been read yet.")).to_be_visible()
    assert settled.settings()["summarizer"] == "gemini" and settled.saved["gemini"] == "pretend-key"


def test_a_new_gmail_is_kept_right_away_but_other_changes_wait(settled):
    page, gmail = settled.page, section(settled.page, "Gmail")
    page.get_by_label("Parents’ first names").fill("Someone Else")
    gmail.get_by_role("button", name="Change it").click()
    gmail.get_by_label("Gmail address").fill("typo@example.com")
    gmail.get_by_role("button", name="Back").click()
    expect(gmail.get_by_text("Connected to pat.doe@example.com")).to_be_visible()
    gmail.get_by_role("button", name="Change it").click()
    expect(gmail.get_by_label("Gmail address")).to_have_value("pat.doe@example.com")
    gmail_step(gmail, "new@example.com")
    expect(gmail.get_by_text("Connected to new@example.com")).to_be_visible()
    press(page, "Close")
    press(page, "Close without saving")
    expect(page.get_by_text("Nothing has been read yet.")).to_be_visible()
    after = settled.settings()
    assert (
        after["gmail"] == "new@example.com"
        and after["parents"] == ["Pat", "Kim"]
        and after["forwarders"] == ["kim@example.com"]
    )


def test_removing_the_app_asks_first(settled):
    page = settled.page
    press(page, "Remove this app and its data")
    press(page, "Keep it")
    assert settled.saved
    press(page, "Remove this app and its data")
    press(page, "Delete everything")
    expect(page.get_by_role("heading", name="Removed")).to_be_visible()
    assert not settled.saved and not (settled.home / "family.json").exists()


def test_the_checklist_is_ticked_hidden_and_brought_back(settled):
    page = settled.page
    press(page, "Close")
    card = section(page, "School emails")
    expect(card.get_by_role("heading", name="Turn on school emails")).to_be_visible()
    boxes = card.get_by_role("checkbox")
    needed = [
        i
        for i in range(boxes.count())
        if "(optional)" not in card.get_by_role("listitem").nth(i).locator("summary").inner_text()
    ]
    assert needed
    expect(card.locator("ol").first).to_be_hidden()  # instructions stay closed until opened
    card.locator("summary").first.click()
    expect(card.locator("ol").first).to_be_visible()
    for i in [i for i in needed if not boxes.nth(i).is_checked()]:
        with page.expect_response("**/api/checklist"):
            boxes.nth(i).click()
    expect(card.get_by_text("School emails are on")).to_be_visible()
    assert len(settled.settings()["checklist"]["done"]) == len(needed)
    press(page, "Hide this")
    expect(card).to_have_count(0)
    assert settled.settings()["checklist"]["hidden"] is True
    page.reload()
    press(page, "Settings")
    press(page, "Show the checklist")
    expect(card).to_be_visible()


@pytest.mark.parametrize("width", [375, 768, 1100, 1280, 1400])
def test_nothing_runs_off_the_page(settled, width):
    page = settled.page
    page.set_viewport_size({"width": width, "height": 900})
    fits = "() => document.documentElement.scrollWidth <= innerWidth"
    assert page.evaluate(fits)
    press(page, "Close")
    expect(page.get_by_text("Nothing has been read yet.")).to_be_visible()
    assert page.evaluate(fits)


def test_a_tick_that_could_not_be_saved_is_taken_back(settled):
    page = settled.page
    press(page, "Close")
    box = section(page, "School emails").get_by_role("checkbox", checked=False).first
    label = box.get_attribute("aria-label")
    page.route("**/api/checklist", lambda route: route.fulfill(status=400, json={"error": "It could not be saved"}))
    box.click()
    expect(page.get_by_text("It could not be saved")).to_be_visible()
    expect(page.get_by_label(label, exact=True)).not_to_be_checked()
    page.unroute("**/api/checklist")
    page.get_by_label(label, exact=True).click()
    expect(page.get_by_text("It could not be saved")).not_to_be_visible()
    expect(page.get_by_label(label, exact=True)).to_be_checked()
    assert len(settled.settings()["checklist"]["done"]) == 2
