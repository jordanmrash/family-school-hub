"""Invented assignments, in the form Canvas's calendar link sends."""

from datetime import date, datetime

import pytest

import household
import main
import pipeline
from runstate import CHICAGO
from sources import canvas
from tests.test_household import FAMILY, make
from tests.test_pipeline import FakeStore

LINK = "https://op97.instructure.com/feeds/calendars/user_AbC123xyz.ics"
NOW = datetime(2026, 12, 14, 8, tzinfo=CHICAGO)


def event(uid, when, title):
    return f"BEGIN:VEVENT\nUID:{uid}\n{when}\nSUMMARY:{title}\nDESCRIPTION:private notes\nEND:VEVENT\n"


ICS = (
    "BEGIN:VCALENDAR\nVERSION:2.0\nPRODID:x\n"
    + event(
        "event-assignment-3",
        "DTSTART:20261218T055900Z\nDTEND:20261218T055900Z",
        "Map [draft] quiz [Social Science 6 - Doe]",
    )
    + event("event-assignment-1", "DTSTART;VALUE=DATE:20261215", "Lab report\\, part 1 [Science 6]")
    + event("event-assignment-2", "DTSTART;VALUE=DATE:20261213", "Yesterday [Science 6]")
    + event("event-assignment-override-4", "DTSTART;VALUE=DATE:20261216", "No course")
    + event("event-assignment-5", "DTSTART;VALUE=DATE:20270901", "Far away [Science 6]")
    + event("event-calendar-event-9", "DTSTART;VALUE=DATE:20261215", "Personal plan [Kid]")
    + "END:VCALENDAR\n"
).replace("\n", "\r\n")


def family(**kid):
    return make(students=[k | (kid if k["firstName"] == "Benjamin" else {}) for k in FAMILY["students"]])


def test_keeps_only_coming_work_with_its_class():
    assert canvas.work(ICS, date(2026, 12, 14)) == [
        {"course": "Science 6", "title": "Lab report, part 1", "due": "2026-12-15"},
        {"course": "Canvas", "title": "No course", "due": "2026-12-16"},
        {"course": "Social Science 6 - Doe", "title": "Map [draft] quiz", "due": "2026-12-17"},
    ]  # 11:59 PM here, already the 18th in UTC


def test_a_sign_in_page_is_not_an_empty_calendar():
    for text in ("<html>Log in</html>", ""):
        with pytest.raises(canvas.CanvasError):
            canvas.work(text, NOW.date())
    assert canvas.work("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:x\r\nEND:VCALENDAR\r\n", NOW.date()) == []


def test_only_the_districts_canvas_links_are_opened():
    assert canvas.check(f" {LINK} ") == LINK
    for bad in (
        LINK.replace("https", "http"),
        LINK + "?x=1",
        LINK.replace("op97.", "op97.evil."),
        LINK.replace(".com", ".com.evil.example"),
        "https://op97.instructure.com/calendar",
        "file:///etc/passwd",
    ):
        with pytest.raises(canvas.CanvasError):
            canvas.check(bad)


def test_canvas_is_read_only_for_kids_who_use_it():
    students, config = family(canvas=True)
    assert [k for k, p in students.items() if p["canvas"]] == ["ben"]
    assert "canvas" in household.sources(students, config) and "canvas" not in household.sources(*make())
    assert "canvas" in pipeline.uses(students)["ben"] and "canvas" not in pipeline.uses(students)["cal"]
    assert not any(
        p["canvas"] for p in make(students=[FAMILY["students"][0] | {"canvas": True}])[0].values()
    )  # not a Canvas school


def test_work_is_saved_for_the_right_kid_and_replaced_each_time(monkeypatch):
    students, config = family(canvas=True)
    store, asked = FakeStore(), []
    monkeypatch.setattr(
        canvas,
        "read",
        lambda kid, today: asked.append(kid) or [{"course": "Art", "title": f"Work {len(asked)}", "due": "2026-12-15"}],
    )
    for _ in range(2):
        main.run_canvas(store, students, config, NOW)
    doc = store.get("ben", "meta", "canvas")
    assert asked == ["ben", "ben"] and doc["asOf"] == "2026-12-14" and [i["title"] for i in doc["items"]] == ["Work 2"]
    assert doc["items"][0]["missing"] is False and not store.get("cal", "meta", "canvas")


def test_one_kids_broken_link_does_not_stop_the_other(monkeypatch):
    students, config = make(students=[k | {"canvas": True} for k in FAMILY["students"]])

    def read(kid, today):
        if kid == "ben":
            raise canvas.CanvasError("no")
        return []

    monkeypatch.setattr(canvas, "read", read)
    store = FakeStore()
    with pytest.raises(canvas.CanvasError):
        main.run_canvas(store, students, config, NOW)
    assert store.get("cal", "meta", "canvas") and main.describe(canvas.CanvasError("no")) == "no"
