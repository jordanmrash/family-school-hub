"""The invented family end to end: nothing may land on the wrong kid."""

import json

import pytest

import main
import pipeline
from llm import runner
from parsers import FormatChanged
from parsers import skyward as sky
from tests.test_classroom import Mail as DigestMail
from tests.test_classroom import page
from tests.test_household import make
from tests.test_merge import BOOK
from tests.test_pipeline import NOW, PS, FakeStore, Mail
from tests.test_powerschool import ATTENDANCE, PROGRESS, SUMMARY
from tests.test_skyward import GRADEBOOK
from tests.test_skyward_alerts import DAILY

STUDENTS, CONFIG = make()


def mails(name):
    swap = lambda t: t.replace("Alex R.", name)
    return [
        Mail(PS, f"Progress report for {name}", swap(PROGRESS)),
        Mail(PS, "Progress Report From School", swap(SUMMARY)),
        Mail(PS, f"Detailed attendance report for {name}", swap(ATTENDANCE)),
    ]


def test_two_kids_at_one_school_stay_apart():
    store = FakeStore()
    ben, cal = mails("Benjamin D."), mails("Calvin D.")
    cal[0].text = cal[0].text.replace("B+", "D")
    cal[1].text = cal[1].text.replace("B+", "D")
    found = pipeline.read_mail(ben + cal, STUDENTS)
    assert not found.errors
    pipeline.save_mail(store, found, NOW)
    grade = lambda s: store.get(s, "meta", "grades")["courses"][0]["grade"]
    assert (grade("ben"), grade("cal")) == ("B+", "D")
    assert (
        store.collection("ben", "attendance")
        and store.collection("cal", "attendance")
        and not store.collection("ava", "attendance")
    )


def test_an_email_naming_two_kids_or_none_is_refused():
    both = mails("Benjamin D.")[1]
    both.text += "\nCalvin D."
    found = pipeline.read_mail([both, mails("Zed Q.")[0]], STUDENTS)
    assert len(found.errors) == 2 and not found.mail


def test_a_name_inside_a_longer_name_does_not_match():
    students = {"ann": {"portal": "powerschool", "portalName": "Ann D."}}
    assert pipeline.read_mail(mails("JoAnn D."), students).errors


def test_skyward_attendance_matches_the_whole_first_name():
    mail = Mail("do.not.reply@oprfhs.org", "Today's Attendance Entries for X", DAILY.replace("ALEX", "AVERYLYN"))
    assert pipeline.read_mail([mail], STUDENTS).errors
    mail.text = DAILY.replace("ALEX", "AVERY")
    assert list(pipeline.read_mail([mail], STUDENTS).mail) == ["ava"]


def test_classroom_summary_goes_to_the_kid_it_names():
    lines = page().replace("ALEX DOE", "CALVIN DOE")
    found = pipeline.read_classroom([DigestMail(lines)], STUDENTS)
    assert [s for s, _ in found.digests] == ["cal"]


def test_skyward_page_must_show_only_the_expected_kid():
    label = '<div id="sf_StudentLabel">AVERY B. DOE</div>'
    sky.check_student(label + GRADEBOOK, "AVERY")
    for html in (
        label.replace("AVERY", "ZOE") + GRADEBOOK,
        label.replace("AVERY B. DOE", "All Students") + GRADEBOOK,
        label + GRADEBOOK + GRADEBOOK.replace("classDesc_9_", "classDesc_8_"),
        GRADEBOOK,
    ):
        with pytest.raises(FormatChanged):
            sky.check_student(html, "AVERY")


def test_one_failing_skyward_sign_in_does_not_stop_the_other(monkeypatch):
    kids = {"a": {"portal": "skyward", "portalName": "A"}, "b": {"portal": "skyward", "portalName": "B"}}
    store = FakeStore()

    def read(student, profile):
        if student == "a":
            raise main.Paused("paused")
        return BOOK

    monkeypatch.setattr(main, "read_skyward", read)
    with pytest.raises(main.Paused):
        main.run_skyward(store, kids, {}, NOW)
    assert store.get("b", "meta", "grades") and not store.get("a", "meta", "grades")


def test_website_is_told_who_the_kids_are_and_where_grades_come_from(monkeypatch):
    store = FakeStore()
    monkeypatch.setitem(
        main.SOURCES,
        "gmail",
        lambda *a: pipeline.save_mail(store, pipeline.read_mail(mails("Benjamin D."), STUDENTS), NOW),
    )
    main.sync(store, ["gmail"], STUDENTS, CONFIG, NOW)
    assert store.get("parents", "meta", "household") == {"students": ["ava", "ben", "cal"], "summaries": True}
    profile = store.get("ben", "meta", "current_state")["profile"]
    assert (profile["source"], profile["upcoming"]) == ("PowerSchool", "canvas")
    assert "Benjamin" not in json.dumps(profile)


def test_status_lists_only_what_each_kid_uses():
    store = FakeStore()
    pipeline.save_status(store, {"gmail": None, "skyward": None, "summaries": None}, NOW, STUDENTS)
    used = lambda s: sorted(store.get(s, "meta", "sync_status")["sources"])
    assert (used("ava"), used("ben"), used("parents")) == (["gmail", "skyward"], ["gmail"], ["summaries"])


def test_ai_instructions_describe_this_family():
    text, schema = runner.prompt(CONFIG["parents"], STUDENTS, runner.RULES), runner.schema(STUDENTS)
    assert (
        "Pat and Kim" in text and "Ava (also Avery), 10th grade, Oak Park and River Forest High School (OPRFHS)" in text
    )
    assert "Ben (also Benjamin), 7th grade, Percy Julian Middle School (Julian, District 97)" in text
    assert schema["properties"]["student"]["enum"] == ["ava", "ben", "cal", "both"]
    one = {"ben": STUDENTS["ben"]}
    assert "one busy parent, Pat" in runner.prompt(CONFIG["parents"][:1], one, runner.RULES) and runner.schema(one)[
        "properties"
    ]["student"]["enum"] == ["ben", "both"]


def test_a_new_kid_gets_the_long_first_look_back():
    store = FakeStore()
    pipeline.save_status(store, {"gmail": None}, NOW, {"ben": STUDENTS["ben"]})
    look = lambda owners: main.look_back(store, owners, "gmail", CONFIG, NOW)
    assert look(["ben"]) == 7 and look(["ben", "cal"]) == 30
