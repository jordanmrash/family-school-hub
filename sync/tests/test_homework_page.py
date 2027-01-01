"""The Homework tab, the student view and the parent PIN, in a real browser."""

import re
import threading
import time
from datetime import datetime, timedelta

import pytest
from playwright.sync_api import expect

import household
import server
from runstate import CHICAGO
from store.local import Local
from tests.test_household import FAMILY
from tests.test_server import site  # noqa: F401 (a fixture)
from tests.test_setup_page import WEB, browser, home  # noqa: F401 (fixtures)

pytestmark = pytest.mark.skipif(not WEB.exists(), reason="the website isn't built")
DONE, TURNED_IN, CLOSED = "Done", "Turned in, awaiting grade", "Can’t be turned in anymore"


def day(n):
    return (datetime.now(CHICAGO).date() + timedelta(days=n)).isoformat()


@pytest.fixture
def hub(home):  # noqa: F811
    household.save(FAMILY, home.home / "family.json")
    course = {
        "courseId": "chem",
        "name": "CHEMISTRY",
        "teacher": "OKAFOR, LEE",
        "period": "1",
        "term": "Q2",
        "grade": "B",
        "percent": 80.0,
        "score": None,
        "scoreMax": None,
        "grades": {},
        "categories": [],
    }
    stamp = datetime.now(CHICAGO).isoformat()
    for kid, name in (("ava", "Ava"), ("ben", "Ben")):
        Local().write(
            kid,
            "meta",
            {
                "sync_status": {
                    "sources": {"skyward": {"lastAttempt": stamp, "lastSuccess": stamp, "error": None, "stale": False}}
                }
            },
        )
        Local().write(
            kid,
            "meta",
            {
                "current_state": {
                    "lastUpdated": datetime.now(CHICAGO).isoformat(),
                    "gradesAsOf": day(0),
                    "courses": [course],
                    "kpis": {"pastDue": 1, "ungraded": 0},
                    "weekAgo": None,
                    "attendance": [],
                    "profile": {
                        "name": name,
                        "school": "OPRFHS",
                        "grade": 10,
                        "source": "Skyward",
                        "upcoming": "classroom",
                    },
                },
                "classroom": {
                    "asOf": day(0),
                    "posts": [],
                    "items": [
                        {
                            "course": "Geometry",
                            "title": "Circles problem set",
                            "due": day(1),
                            "firstSeen": day(-1),
                            "missing": False,
                        }
                    ],
                },
            },
        )
    Local().write(
        "ava",
        "assignments",
        {
            "sky-1": {
                "source": "skyward",
                "courseId": "chem",
                "course": "CHEMISTRY",
                "term": "Q2",
                "title": "Lab report",
                "date": day(-8),
                "category": None,
                "mark": None,
                "points": None,
                "possible": 10,
                "counts": True,
                "absent": None,
                "status": "past_due",
            }
        },
    )
    home.saved["skyward"] = "connected"
    home.begin()
    tab(home.page, "Homework")
    return home


def group(page, name):
    return page.get_by_role("region", name=name, exact=True)


def tab(page, name):
    page.get_by_role("navigation", name="Sections").get_by_role("button", name=re.compile(f"^{name}")).click()


def test_checking_off_homework_is_kept(hub):
    page = hub.page
    expect(page.get_by_text("2 to do, 1 past due")).to_be_visible()
    expect(group(page, "Past due").get_by_text("School says missing")).to_be_visible()
    with page.expect_response("**/api/homework"):  # the page shows it at once; reloading has to wait until it's saved
        page.get_by_label("Done: Circles problem set").check()
    expect(group(page, DONE).get_by_text("Circles problem set")).to_be_visible()
    expect(group(page, DONE).get_by_text("Changed by a parent")).to_be_visible()
    assert "\n• " not in group(page, DONE).inner_text()
    expect(group(page, "Due tomorrow")).to_have_count(0)
    page.reload()
    tab(page, "Homework")
    expect(page.get_by_label("Done: Circles problem set")).to_be_checked()
    page.get_by_label("Done: Circles problem set").uncheck()
    expect(group(page, "Due tomorrow").get_by_text("Circles problem set")).to_be_visible()


def test_past_due_work_that_is_only_done_still_has_to_be_turned_in(hub):
    page = hub.page
    page.get_by_label("Done: Lab report").check()
    expect(group(page, DONE).get_by_text("Still needs to be turned in")).to_be_visible()
    tab(page, "Snapshot")
    expect(page.get_by_role("button", name=re.compile("^Past due"))).to_contain_text("Needs action")


@pytest.mark.parametrize("status", [TURNED_IN, CLOSED])
def test_a_new_status_leaves_the_past_due_count_everywhere(hub, status):
    page = hub.page
    page.get_by_label("Status of Lab report").select_option(label=status)
    expect(group(page, status).get_by_text("Lab report", exact=True)).to_be_visible()
    expect(group(page, status).get_by_text("School says missing")).to_be_visible()
    tab(page, "Snapshot")
    expect(page.get_by_role("button", name=re.compile("^Past due"))).to_contain_text("All clear")
    expect(page.get_by_text("Nothing is marked missing this term.")).to_be_visible()
    tab(page, "Assignments")
    row = page.get_by_role("listitem").filter(has_text="Lab report")
    expect(row).to_contain_text(status)
    expect(row.get_by_role("checkbox")).to_have_count(0)  # checking off lives in Homework now
    page.get_by_role("button", name="Past due", exact=True).click()
    expect(page.get_by_text("Lab report")).to_have_count(0)


def test_adding_and_removing_homework(hub):
    page = hub.page
    page.get_by_role("button", name="Add homework").click()
    page.get_by_role("button", name="Add", exact=True).click()
    expect(page.get_by_role("alert")).to_be_visible()
    page.get_by_label("What is it?").fill("<b>Study</b> for quiz")
    page.get_by_label("Class", exact=True).select_option(label="Chemistry")
    page.get_by_label("Due (optional)").fill(day(3))
    page.get_by_role("button", name="Add", exact=True).click()
    expect(group(page, "Coming up").get_by_text("<b>Study</b> for quiz", exact=True)).to_be_visible()
    expect(group(page, "Coming up")).to_contain_text("Added by a parent")
    expect(page.get_by_label("What is it?")).to_have_count(0)
    expect(page.get_by_role("button", name="Remove Circles problem set")).to_have_count(0)
    page.get_by_role("button", name="Remove <b>Study</b> for quiz").click()
    expect(page.get_by_text("for quiz")).to_have_count(0)


def test_a_change_that_could_not_be_saved_is_taken_back(hub, monkeypatch):
    def broken(body):
        raise OSError("disk")

    monkeypatch.setitem(server.POSTS, "/api/homework", broken)
    hub.page.get_by_label("Done: Circles problem set").click()
    expect(hub.page.get_by_role("alert")).to_contain_text("Something went wrong")
    expect(hub.page.get_by_label("Done: Circles problem set")).not_to_be_checked()


def test_the_student_view_and_the_pin(hub):
    page = hub.page
    page.get_by_role("button", name="Settings").click()
    page.get_by_label("New PIN").fill("12")
    page.get_by_role("button", name="Set PIN").click()
    expect(page.get_by_role("alert")).to_be_visible()
    page.get_by_label("New PIN").fill("4821")
    page.get_by_role("button", name="Set PIN").click()
    expect(page.get_by_role("button", name="Remove PIN")).to_be_visible()
    page.get_by_role("button", name="Close", exact=True).click()
    page.get_by_role("button", name="Student view").click()
    for _ in range(2):  # and again after opening the page anew
        expect(page.get_by_role("button", name="Parent view")).to_be_visible()
        for hidden in ("Settings", "Communications", "Ben", "Student view"):
            expect(page.get_by_role("button", name=hidden)).to_have_count(0)
        expect(page.get_by_label("How often to update")).to_have_count(0)
        expect(page.get_by_role("button", name="Refresh")).to_be_visible()
        page.reload()
    tab(page, "Homework")
    page.get_by_label("Done: Lab report").check()
    expect(page.get_by_text("Changed by Ava")).to_be_visible()
    page.get_by_role("button", name="Parent view").click()
    page.get_by_label("Parent PIN").fill("0000")
    page.get_by_role("button", name="Open parent view").click()
    expect(page.get_by_role("alert")).to_be_visible()
    page.get_by_label("Parent PIN").fill("4821")
    page.get_by_role("button", name="Open parent view").click()
    expect(page.get_by_role("button", name="Settings")).to_be_visible()
    expect(page.get_by_role("button", name="Ben")).to_be_visible()
    page.get_by_role("button", name="Student view").click()
    page.get_by_role("button", name="Parent view").click()
    expect(page.get_by_label("Parent PIN")).to_have_value("")  # never left filled in for the next person
    expect(page.get_by_role("alert")).to_have_count(0)


def test_without_a_pin_the_parent_view_opens_at_once(hub):
    hub.page.get_by_role("button", name="Ben").click()
    hub.page.get_by_role("button", name="Student view").click()
    expect(hub.page.get_by_role("heading", name="Ben’s Hub")).to_be_visible()
    hub.page.get_by_role("button", name="Parent view").click()
    expect(hub.page.get_by_role("button", name="Settings")).to_be_visible()


@pytest.mark.parametrize("width", [375, 768, 1100, 1280])
def test_nothing_runs_off_the_homework_page(hub, width):
    page = hub.page
    page.set_viewport_size({"width": width, "height": 900})
    page.get_by_role("button", name="Add homework").click()
    fits = "document.documentElement.scrollWidth <= innerWidth"
    assert page.evaluate(fits)
    page.get_by_role("button", name="Student view").click()
    expect(page.get_by_role("button", name="Parent view")).to_be_visible()
    assert page.evaluate(fits)


def test_a_change_shows_at_once_even_when_saving_is_slow(hub, monkeypatch):
    page, go, real = hub.page, threading.Event(), server.POSTS["/api/homework"]
    page.get_by_label("Done: Circles problem set").check()
    expect(group(page, DONE).get_by_text("Changed by a parent")).to_be_visible()
    monkeypatch.setitem(server.POSTS, "/api/homework", lambda body: (go.wait(10), real(body))[1])
    try:
        page.get_by_label("Done: Circles problem set").click()
        expect(group(page, "Due tomorrow").get_by_text("Circles problem set")).to_be_visible(timeout=3000)
        expect(page.get_by_text("Changed by")).to_have_count(0)
    finally:
        go.set()


def test_two_quick_changes_are_both_kept(hub, monkeypatch):
    page, real, waits = hub.page, server.POSTS["/api/homework"], [0.8, 0]
    monkeypatch.setitem(
        server.POSTS, "/api/homework", lambda body: (time.sleep(waits.pop(0) if waits else 0), real(body))[1]
    )
    page.get_by_label("Done: Circles problem set").click()
    page.get_by_label("Done: Lab report").click()
    page.wait_for_timeout(1500)
    for title in ("Circles problem set", "Lab report"):
        expect(page.get_by_label(f"Done: {title}")).to_be_checked()
    assert len(Local().get("ava", "homework", "marks")) == 2


def test_old_information_is_still_pointed_out(hub):
    Local().write(
        "ava",
        "meta",
        {
            "sync_status": {
                "sources": {"skyward": {"lastAttempt": day(-9), "lastSuccess": None, "error": "x", "stale": True}}
            }
        },
    )
    hub.page.reload()
    tab(hub.page, "Homework")
    expect(hub.page.get_by_text("out of date")).to_be_visible()


def test_the_snapshot_lists_what_is_left_to_do(hub):
    page = hub.page
    page.get_by_role("button", name="Add homework").click()
    page.get_by_label("What is it?").fill("Study for quiz")
    page.get_by_label("Due (optional)").fill(day(2))
    page.get_by_label("Due (optional)").press("Enter")
    expect(group(page, "Coming up").get_by_text("Study for quiz")).to_be_visible()
    page.get_by_label("Done: Circles problem set").check()
    tab(page, "Snapshot")
    expect(page.get_by_text("Study for quiz")).to_be_visible()
    expect(page.get_by_role("main").get_by_text("Circles problem set")).to_have_count(
        0
    )  # Ben's is still in the alerts above


def test_the_snapshot_says_when_it_does_not_know_what_is_due(hub):
    Local().write("ava", "meta", {"classroom": None})
    hub.page.reload()
    stat = hub.page.get_by_role("button", name=re.compile("^Upcoming"))
    expect(stat).to_contain_text("–")
    expect(stat).to_contain_text("Waiting for Classroom emails")
    expect(hub.page.get_by_text("Waiting for Classroom emails.", exact=True)).to_be_visible()


def test_a_student_page_without_grades_can_still_be_left(hub):
    hub.page.get_by_role("button", name="Student view").click()
    expect(hub.page.get_by_role("button", name="Parent view")).to_be_visible()
    Local().write("ava", "meta", {"current_state": None})
    hub.page.reload()
    expect(hub.page.get_by_role("button", name="Parent view")).to_be_visible()
    expect(hub.page.get_by_role("button", name="Settings")).to_have_count(0)
    hub.page.get_by_role("button", name="Parent view").click()
    expect(hub.page.get_by_role("button", name="Settings")).to_be_visible()
