"""Invented Google Classroom summaries, in the layout of the real ones."""

import json
from datetime import datetime

import pytest

import pipeline
from parsers import FormatChanged, classroom
from runstate import CHICAGO
from tests.test_pipeline import NAMES, FakeStore

FROM = "Google Classroom <no-reply@classroom.google.com>"
NOW = datetime(2026, 12, 14, 18, 30, tzinfo=CHICAGO)
LINES = """Please look at this, my private note
Subject:
Daily summary for ALEX DOE
Reply-To:
Daily summary for ALEX DOE
Dec 14, 2026
View in Classroom:
Art 1
Pottery - 2nd
Missing from last week
Art 1
Sketch 4
On paper. See Ms. Roe.
Due Dec 10
View in Classroom
Due in the next few days
Pottery - 2nd
Bowl #2 (due Th)
Due Dec 17
View in Classroom
Art 1
New assignments
Color wheel
Due Jan 8
View in Classroom
Posted on Dec 14, 2026, 1:19:59 PM by Jane Roe
Sketch 5
View in Classroom
Posted on Dec 14, 2026, 1:20:59 PM by Jane Roe
New material
Slides 12/14
View in Classroom
Posted on Dec 14, 2026, 2:00:00 PM by Jane Roe
Pottery - 2nd
New announcement
Happy Monday
HW: watch https://video.example/x
Posted on Dec 14, 2026, 11:00:00 AM by Bo Poe
Don't see a class? Contact the teacher.
Notification settings""".split("\n")


def page(lines=LINES):
    return "".join(f'<div><a href="https://c.gle/SECRET">{l}</a></div>' for l in lines)


class Mail:
    def __init__(self, html, subject="Daily summary for ALEX DOE", sender=FROM, ms=1):
        self.html, self.subject, self.sender, self.received_ms, self.text = html, subject, sender, ms, ""


def test_parse():
    d = classroom.parse(page())
    assert (d["student"], d["date"]) == ("ALEX DOE", "2026-12-14")
    got = [(w["course"], w["title"], w["due"], w["section"]) for w in d["work"]]
    assert got == [
        ("Art 1", "Sketch 4", "2026-12-10", "missing"),
        ("Pottery - 2nd", "Bowl #2 (due Th)", "2026-12-17", "soon"),
        ("Art 1", "Color wheel", "2027-01-08", "new"),
        ("Art 1", "Sketch 5", None, "new"),
    ]
    assert [(p["course"], p["kind"], p["text"], p["posted"]) for p in d["posts"]] == [
        ("Art 1", "material", "Slides 12/14", "2026-12-14"),
        ("Pottery - 2nd", "announcement", "Happy Monday\nHW: watch", "2026-12-14"),
    ]


def test_links_and_the_forwarding_note_are_never_kept():
    text = json.dumps(classroom.parse(page()))
    assert "c.gle" not in text and "SECRET" not in text and "private note" not in text


@pytest.mark.parametrize(
    "lines",
    [
        ["hello"],
        LINES[:6],
        [l if l != "Due Dec 17" else "Due whenever" for l in LINES],
        [l if l != "New announcement" else "Fresh news" for l in LINES],
    ],
)
def test_changed_layout_is_an_error(lines):
    with pytest.raises(FormatChanged):
        classroom.parse(page(lines))


def save(store, *mails, forwarders=()):
    found = pipeline.read_classroom(mails, NAMES, forwarders)
    pipeline.save_classroom(store, found, NOW)
    return found


def test_saved_for_the_right_student():
    store = FakeStore()
    assert not save(store, Mail(page())).errors
    doc = store.get("ava", "meta", "classroom")
    assert doc["asOf"] == "2026-12-14" and len(doc["items"]) == 4 and len(doc["posts"]) == 2
    assert [i["title"] for i in doc["items"] if i["missing"]] == ["Sketch 4"]


def test_work_announced_once_is_remembered_and_a_new_due_date_replaces_the_old():
    store = FakeStore()
    save(store, Mail(page()))
    later = [l.replace("Dec 14, 2026", "Dec 15, 2026").replace("Due Dec 17", "Due Dec 18") for l in LINES]
    cut = later.index("New assignments") - 1
    save(store, Mail(page(later[:cut] + LINES[-2:]), ms=2))
    items = {i["title"]: i for i in store.get("ava", "meta", "classroom")["items"]}
    assert items["Color wheel"]["due"] == "2027-01-08" and items["Bowl #2 (due Th)"]["due"] == "2026-12-18"


def test_rereading_changes_nothing():
    store = FakeStore()
    save(store, Mail(page()))
    before = json.dumps(store.get("ava", "meta", "classroom"))
    save(store, Mail(page()))
    assert json.dumps(store.get("ava", "meta", "classroom")) == before


def test_only_google_or_a_listed_forwarder_is_trusted():
    fwd = Mail(page(), "Fwd: Daily summary for ALEX DOE", "Pat <pat@example.com>")
    for forwarders, saved in (((), False), (("pat@example.com",), True)):
        store = FakeStore()
        save(store, fwd, forwarders=forwarders)
        assert bool(store.docs) is saved


def test_unknown_student_is_rejected():
    store = FakeStore()
    assert save(store, Mail(page([l.replace("ALEX", "ZED") for l in LINES]))).errors and not store.docs
