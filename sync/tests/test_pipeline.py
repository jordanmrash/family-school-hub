"""Invented data; a pretend database."""

from datetime import datetime
from zoneinfo import ZoneInfo

import pipeline
from parsers.skyward import parse_detail  # noqa: F401
from tests.test_merge import BOOK
from tests.test_powerschool import ATTENDANCE, PROGRESS, SUMMARY
from tests.test_skyward_alerts import DAILY

NOW = datetime(2026, 12, 13, 18, 30, tzinfo=ZoneInfo("America/Chicago"))
PS = "X <no-reply@rackspace.powerschool.com>"


class Mail:
    def __init__(self, sender, subject, text, ms=1796969133000):
        self.id, self.sender, self.subject, self.text, self.received_ms = "m", sender, subject, text, ms


class FakeStore:
    def __init__(self):
        self.docs = {}

    def collection(self, student, name):
        return {k[2]: v for k, v in self.docs.items() if k[:2] == (student, name)}

    def get(self, student, name, key):
        return self.docs.get((student, name, key))

    def write(self, student, name, docs):
        self.docs |= {(student, name, k): v for k, v in docs.items()}


MAILS = [
    Mail(PS, "Progress report for Alex R.", PROGRESS),
    Mail(PS, "Progress Report From School", SUMMARY),
    Mail(PS, "Detailed attendance report for Alex R.", ATTENDANCE),
    Mail("do.not.reply@oprfhs.org", "Today's Attendance Entries for ALEX B DOE", DAILY),
]
NAMES = {
    "ava": {"name": "J", "portal": "skyward", "portalName": "ALEX", "upcoming": "classroom"},
    "ben": {"name": "S", "portal": "powerschool", "portalName": "Alex R.", "upcoming": "canvas"},
}


def test_newest_report_wins_regardless_of_order():
    older = Mail(PS, "Progress report for Alex R.", PROGRESS.replace("B+", "F"), ms=1796900000000)
    for order in (MAILS + [older], [older] + MAILS):
        found = pipeline.read_mail(order, NAMES)
        assert next(iter(found.mail["ben"].reports.values()))["grade"] == "B+" and not found.errors


def test_one_unreadable_email_does_not_stop_the_rest():
    found = pipeline.read_mail(MAILS + [Mail(PS, "Progress report for Alex R.", "garbage")], NAMES)
    assert len(found.mail["ben"].reports) == 1 and len(found.errors) == 1 and "garbage" not in found.errors[0]


def test_report_for_another_student_is_rejected():
    found = pipeline.read_mail([Mail(PS, "Progress report for Z", PROGRESS.replace("Alex", "Zed"))], NAMES)
    assert not found.mail and found.errors


def test_full_save():
    store = FakeStore()
    pipeline.save_mail(store, pipeline.read_mail(MAILS, NAMES), NOW)
    pipeline.save_skyward(store, "ava", BOOK, NOW)
    pipeline.save_status(store, {"gmail": None, "skyward": None}, NOW, NAMES)
    for s in ("ava", "ben"):
        pipeline.derive(store, s, NAMES[s], NOW)
    ava, ben = (store.get(s, "meta", "current_state") for s in ("ava", "ben"))
    assert ava["kpis"]["pastDue"] == 2 and ava["courses"][0]["grade"] == "C+"
    assert ben["courses"][0]["grade"] == "B+" and ben["gradesAsOf"] == "2026-12-11"
    assert ava["attendance"][0]["entries"][0]["note"] == "Teacher Entered Tardy"
    assert store.get("ava", "daily_snapshots", "2026-12-13")["pastDue"] == 2
    assert store.get("ava", "meta", "sync_status")["sources"]["skyward"]["stale"] is False


def test_failed_source_keeps_old_grades_and_is_marked_stale():
    store = FakeStore()
    pipeline.save_skyward(store, "ava", BOOK, NOW)
    pipeline.save_status(store, {"skyward": None}, NOW, NAMES)
    pipeline.derive(store, "ava", NAMES["ava"], NOW)
    later = NOW.replace(day=14)
    pipeline.save_status(store, {"skyward": "Skyward broke"}, later, NAMES)
    pipeline.derive(store, "ava", NAMES["ava"], later)
    source = store.get("ava", "meta", "sync_status")["sources"]["skyward"]
    assert source["stale"] and source["error"] == "Skyward broke" and source["lastSuccess"] == NOW.isoformat()
    assert store.get("ava", "meta", "current_state")["courses"][0]["grade"] == "C+"
    assert store.get("ava", "daily_snapshots", "2026-12-14")["staleSources"] == ["skyward"]


def test_course_without_a_new_report_keeps_its_assignments():
    store = FakeStore()
    pipeline.save_mail(store, pipeline.read_mail(MAILS, NAMES), NOW)
    before = store.collection("ben", "assignments")
    pipeline.save_mail(store, pipeline.read_mail(MAILS[1:], NAMES), NOW)
    assert store.collection("ben", "assignments") == before


def test_no_powerschool_email_leaves_ben_alone():
    store = FakeStore()
    pipeline.save_mail(store, pipeline.read_mail([], NAMES), NOW)
    assert store.docs == {}


def test_saving_twice_adds_nothing():
    store, sizes = FakeStore(), []
    for _ in range(2):
        pipeline.save_skyward(store, "ava", BOOK, NOW)
        pipeline.save_mail(store, pipeline.read_mail(MAILS, NAMES), NOW)
        sizes.append(len(store.docs))
    assert sizes[0] == sizes[1]
