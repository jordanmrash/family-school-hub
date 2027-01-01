"""Alerts for homework, payments and forms: who sees them, when they come back, and the pop-ups, with a pretend clock."""

import json
import sys
from datetime import datetime

import pytest

import alerts
import app
import household
import notify
import view
from llm.runner import WITHHELD_ACTION
from runstate import CHICAGO
from store.local import Local
from tests.test_household import FAMILY
from tests.test_server import site  # noqa: F401 (a fixture)

STATE = {"profile": {"name": "Ava"}, "courses": []}


def at(text):
    return datetime.fromisoformat(text).replace(tzinfo=CHICAGO)


NOON = at("2027-01-11T12:00")  # a Monday
TODAY, TOMORROW, LATER = "2027-01-11", "2027-01-12", "2027-01-15"


def work(title, due, missing=False):
    return {"course": "Geometry", "title": title, "due": due, "firstSeen": TODAY, "missing": missing}


def mail(action, due=None, student="ava", subject="News", replied=False, received="2027-01-10T09:00:00-06:00"):
    return {
        "student": student,
        "summary": "s",
        "action": action,
        "due": due,
        "from": "Ann Roe",
        "subject": subject,
        "received": received,
        "replied": replied,
        "threadId": "t",
        "mailbox": "m",
    }


@pytest.fixture
def hub(site, monkeypatch):  # noqa: F811
    """The invented family at noon on a school day, and a clock the test can move."""
    household.save(FAMILY, site.home / "family.json")
    for kid in ("ava", "ben", "cal"):
        Local().write(kid, "meta", {"current_state": STATE})
    classroom("ava", work("Circles", TOMORROW))
    site.now, site.sent = NOON, []
    monkeypatch.setattr(alerts, "clock", lambda: site.now)
    monkeypatch.setattr(app, "notify", site.sent.append)

    def post(path, **body):
        code, text = site.call(path, body)
        return code, json.loads(text)

    site.post, site.data = post, lambda: json.loads(site.call("/api/data")[1])
    site.titles = lambda: [a["title"] for a in site.data()["alerts"]]
    site.answer = lambda title, action: post(
        "/api/alerts", id=next(a["id"] for a in site.data()["alerts"] if a["title"] == title), action=action
    )

    def pop(time):
        site.now = at(time)
        before = len(site.sent)
        app.show_alerts()
        return site.sent[before:]

    site.pop = pop
    site.choose = lambda **changes: household.save(FAMILY | {"alerts": changes}, site.home / "family.json")
    return site


def classroom(kid, *items):
    Local().write(kid, "meta", {"classroom": {"asOf": TODAY, "posts": [], "items": list(items)}})


def messages(**found):
    Local().write("parents", "messages", found)


# --- what gets an alert ---


def test_homework_due_today_and_tomorrow_only(hub):
    classroom(
        "ava",
        work("Today", TODAY),
        work("Tomorrow", TOMORROW),
        work("Friday", LATER),
        work("Undated", None),
        work("Yesterday", "2027-01-10"),
        work("Late", TODAY, missing=True),
    )
    hub.post("/api/homework/add", student="ava", title="Typed in", course="", due=TOMORROW)
    assert hub.titles() == ["Today", "Tomorrow", "Typed in"]
    assert hub.data()["alerts"][1] == {
        "id": f"ava/c:Geometry:Tomorrow:{TOMORROW}",
        "kinds": ["homework"],
        "student": "ava",
        "name": "Ava",
        "title": "Tomorrow",
        "note": "Geometry",
        "due": TOMORROW,
    }


@pytest.mark.parametrize("status", ["done", "turned_in", "closed"])
def test_handled_homework_gives_no_alert(hub, status):
    code, reply = hub.post("/api/homework", student="ava", key=f"c:Geometry:Circles:{TOMORROW}", status=status)
    assert code == 200 and reply["alerts"] == [] == hub.titles() and hub.pop("2027-01-11T16:05") == []
    assert [
        a["title"]
        for a in hub.post("/api/homework", student="ava", key=f"c:Geometry:Circles:{TOMORROW}", status="todo")[1][
            "alerts"
        ]
    ] == ["Circles"]


def test_a_canvas_kid_is_read_from_canvas(hub):
    family = FAMILY | {"students": [*FAMILY["students"][:1], FAMILY["students"][1] | {"canvas": True}]}
    household.save(family, hub.home / "family.json")
    classroom("ben", work("Old list", TOMORROW))
    Local().write("ben", "meta", {"canvas": {"asOf": TODAY, "posts": [], "items": [work("Map", TOMORROW)]}})
    assert sorted(hub.titles()) == ["Circles", "Map"]


@pytest.mark.parametrize(
    "action, subject, kinds",
    [
        ("Pay the $12 museum fee.", "News", ["payments"]),
        ("Send $5 for the party.", "News", ["payments"]),
        ("Order a yearbook by Friday.", "News", ["payments"]),
        ("Sign and return the permission slip.", "News", ["forms"]),
        ("Fill out the health form.", "News", ["forms"]),
        ("Return the signed page with $12.", "Trip", ["payments", "forms"]),
        ("Please open this email in Gmail to see what it asks.", "Permission slip for Friday", ["forms"]),
        ("Return it by Friday.", "Band fees", ["payments"]),
        ("Ask Ava to turn in the lab report.", "Missing lab report", []),
        ("Sign up for a conference.", "Conferences", []),
        ("Ask Ava to pay attention to the rubric.", "Essay", []),
        ("Bring a costume in order to take part.", "Play", []),
        ("Reply to say who can come.", "In the form of a play", []),
    ],
)
def test_telling_payments_and_forms_apart(action, subject, kinds):
    assert alerts.kinds(action, subject) == kinds


def test_payments_and_forms_from_email(hub):
    classroom("ava")
    messages(
        a=mail("Pay the fee.", LATER),
        b=mail("Sign the form.", TOMORROW, "both"),
        c=mail("Pay for camp.", "2027-03-01"),
        d=mail("Sign the waiver."),
        e=mail("Pay the old fee.", "2027-01-10"),
        f=mail("Sign the old slip.", received="2026-12-20T09:00:00-06:00"),
        g=mail("Sign the answered form.", TOMORROW, replied=True),
        h=mail("Pay the answered fee.", TOMORROW, replied=True),
        i=mail(None, TOMORROW, subject="Payment received"),
        j=mail("Pay for a kid who left.", TOMORROW, "zoe"),
        k=mail("Reply to the teacher.", TOMORROW),
    )
    found = hub.data()["alerts"]
    assert [(a["title"], a["name"], a["due"]) for a in found] == [
        ("Pay the answered fee.", "Ava", TOMORROW),
        ("Sign the form.", None, TOMORROW),
        ("Pay the fee.", "Ava", LATER),
        ("Sign the waiver.", "Ava", None),
    ]
    assert found[0]["note"] == "Email from Ann Roe: News" and found[0]["id"] == "parents/h"
    household.save(FAMILY | {"summaries": False}, hub.home / "family.json")
    assert hub.titles() == []


def test_a_hidden_email_that_asks_for_something_gives_an_alert_without_its_topic(hub):
    classroom("ava")
    messages(
        a=mail(WITHHELD_ACTION, TOMORROW, subject="Evaluation results"),
        b=mail(WITHHELD_ACTION, subject="Consent for testing"),
        c=mail(None, subject="A hard day"),
        d=mail(WITHHELD_ACTION, LATER, subject="Please call", replied=True),
    )
    found = hub.data()["alerts"]
    assert [(a["id"], a["kinds"], a["due"]) for a in found] == [
        ("parents/a", ["private"], TOMORROW),
        ("parents/b", ["forms"], None),
    ]
    assert all(
        a["title"] == "Open this private email in Gmail to see what it asks."
        and a["note"] == "Email from Ann Roe"
        and a["name"] == "Ava"
        for a in found
    )
    assert hub.pop("2027-01-11T16:05") == [
        "Due tomorrow: A private email to open in Gmail"
    ]  # a pop-up can be seen by anyone, so no name
    hub.choose(private=False)
    assert [a["id"] for a in hub.data()["alerts"]] == ["parents/b"]
    hub.choose()
    hub.post("/api/view", student="ava")
    assert hub.titles() == [] and hub.pop("2027-01-12T07:05") == []


# --- the two buttons ---


def test_dismissing_is_for_good_and_leaves_the_homework_alone(hub):
    code, reply = hub.answer("Circles", "dismiss")
    assert code == 200 and reply == {"alerts": [], "back": None}
    assert hub.data()["students"]["ava"]["homework"]["marks"] == {}
    assert hub.pop("2027-01-11T16:05") == hub.pop("2027-01-12T07:05") == [] and hub.titles() == []


def test_remind_me_later_is_back_the_next_morning(hub):
    assert hub.answer("Circles", "later")[1] == {"alerts": [], "back": "2027-01-12T07:00:00-06:00"}
    assert hub.pop("2027-01-11T16:05") == [] and hub.titles() == []
    hub.now = at("2027-01-12T06:59")
    assert hub.titles() == []
    hub.now = at("2027-01-12T07:00")
    assert hub.titles() == ["Circles"] and len(hub.pop("2027-01-12T07:05")) == 1


@pytest.mark.parametrize(
    "now, back",
    [
        ("2027-01-12T07:30", "2027-01-12T16:00"),
        ("2027-01-12T15:00", "2027-01-12T17:00"),
        ("2027-01-12T18:30", "2027-01-12T20:30"),
    ],
)
def test_work_due_today_comes_back_the_same_day(hub, now, back):
    hub.now = at(now)  # the next morning would be too late
    assert hub.answer("Circles", "later")[1]["back"] == at(back).isoformat()
    hub.now = at(back)
    assert hub.titles() == ["Circles"]


def test_just_after_midnight_the_next_morning_is_the_same_day(hub):
    messages(a=mail("Pay the fee.", LATER))
    hub.now = at("2027-01-12T00:30")
    assert hub.answer("Pay the fee.", "later")[1]["back"] == at("2027-01-12T07:00").isoformat()


@pytest.mark.parametrize("action", ["dismiss", "later"])
def test_a_changed_due_date_brings_it_back(hub, action):
    messages(a=mail("Pay the fee.", LATER))
    hub.answer("Pay the fee.", action)
    hub.answer("Circles", action)
    messages(a=mail("Pay the fee.", TOMORROW))
    classroom("ava", work("Circles", TODAY))
    assert hub.titles() == ["Circles", "Pay the fee."]


@pytest.mark.parametrize("bad", [{"action": "delete"}, {"action": None}, {"id": None}, {"id": ["x"]}])
def test_a_wrong_answer_is_refused(hub, bad):
    assert hub.post("/api/alerts", **({"id": "x", "action": "dismiss"} | bad))[0] == 400 and hub.titles() == ["Circles"]


def test_an_alert_that_is_already_gone_is_no_problem(hub):
    assert hub.post("/api/alerts", id="ava/c:gone", action="dismiss")[0] == 200 and hub.titles() == ["Circles"]


def test_old_answers_are_cleared_out(hub):
    hub.answer("Circles", "dismiss")
    hub.now = at("2027-04-12T12:00")
    classroom("ava", work("Spring", "2027-04-13"))
    hub.answer("Spring", "dismiss")
    assert list(Local().get("parents", "alerts", "seen")) == ["ava/c:Geometry:Spring:2027-04-13"]


# --- the switches ---


def test_each_switch(hub):
    messages(
        a=mail("Pay the fee.", TOMORROW), b=mail("Sign the form.", TOMORROW), c=mail("Sign it and send $5.", TOMORROW)
    )
    both = {"Circles", "Pay the fee.", "Sign the form.", "Sign it and send $5."}
    for changes, gone in (
        ({}, set()),
        ({"homework": False}, {"Circles"}),
        ({"payments": False}, {"Pay the fee."}),
        ({"forms": False}, {"Sign the form."}),
        ({"payments": False, "forms": False}, both - {"Circles"}),
        ({"popups": False}, set()),
        ({"on": False}, both),
    ):
        hub.choose(**changes)
        assert set(hub.titles()) == both - gone, changes
    for changes in ({"on": False}, {"popups": False}):
        hub.choose(**changes)
        assert hub.pop("2027-01-11T16:05") == []


def test_the_choices_are_on_until_changed_and_checked(hub):
    everything = dict.fromkeys(("on", "homework", "payments", "forms", "private", "popups"), True)
    assert household.load()[1]["alerts"] == everything
    for bad in ("yes", [], {"on": "no"}, {"emails": True}, {"on": None}):
        with pytest.raises(household.SetupError):
            household.build(FAMILY | {"alerts": bad})
    hub.choose(homework=False)
    hub.saved.update(gmail="p", gemini="k")
    assert hub.post("/api/finish", settings=FAMILY)[0] == 200  # a page that doesn't know about alerts
    assert household.load()[1]["alerts"] == everything | {"homework": False}


# --- the student view ---


def test_the_student_view_gets_only_its_own_homework(hub):
    classroom("ben", work("Map", TOMORROW))
    messages(a=mail("Pay the fee.", TOMORROW), b=mail("Sign the form.", TOMORROW, "both"))
    hub.choose(popups=True)
    assert hub.post("/api/view", student="ava")[0] == 200
    assert hub.titles() == ["Circles"]
    everything = "".join(hub.call(path)[1] for path in ("/api/data", "/api/setup")) + json.dumps(
        hub.post("/api/alerts", id="parents/a", action="dismiss")[1]
    )
    for private in ("Pay", "Sign", "Ann Roe", "Map", "popups", "payments"):
        assert private not in everything, private
    assert hub.pop("2027-01-11T16:05") == ["Due tomorrow: Circles"]
    assert hub.call("/api/finish", {"settings": {}})[0] == 403
    view.leave()
    assert set(hub.titles()) == {
        "Circles",
        "Map",
        "Pay the fee.",
        "Sign the form.",
    }  # the student's try changed nothing
    assert hub.pop("2027-01-11T16:15") == [
        "Due tomorrow: Pay the fee (Ava), Sign the form, Map (Ben)"
    ]  # Circles has been shown


def test_a_students_dismissal_stays_in_the_student_view(hub):
    hub.post("/api/view", student="ava")
    assert hub.answer("Circles", "dismiss")[1]["alerts"] == [] == hub.titles()
    assert hub.pop("2027-01-11T16:05") == []
    view.leave()
    assert hub.titles() == ["Circles"] and hub.pop("2027-01-11T16:15") == ["Due tomorrow: Circles (Ava)"]
    hub.answer("Circles", "dismiss")
    hub.post("/api/view", student="ben")
    assert hub.titles() == []


def test_a_parents_dismissal_stays_with_the_parents(hub):
    hub.answer("Circles", "dismiss")
    hub.post("/api/view", student="ava")
    assert hub.titles() == ["Circles"]


def test_switched_off_means_off_for_the_student_too(hub):
    hub.choose(on=False)
    hub.post("/api/view", student="ava")
    assert hub.titles() == [] and hub.pop("2027-01-11T16:05") == []


# --- the pop-ups ---


def test_pop_ups_the_afternoon_before_and_that_morning_once_each(hub):
    assert hub.pop("2027-01-11T15:59") == []
    assert hub.pop("2027-01-11T16:08") == ["Due tomorrow: Circles (Ava)"]
    assert hub.pop("2027-01-11T16:18") == hub.pop("2027-01-11T20:50") == hub.pop("2027-01-12T06:50") == []
    assert hub.pop("2027-01-12T07:03") == ["Due today: Circles (Ava)"]
    assert hub.pop("2027-01-12T07:13") == hub.pop("2027-01-12T16:10") == hub.pop("2027-01-13T07:10") == []


def test_a_computer_that_wakes_up_late_stays_quiet_at_night(hub):
    for night in ("2027-01-11T21:00", "2027-01-11T23:40", "2027-01-12T02:00", "2027-01-12T06:59"):
        assert hub.pop(night) == []
    assert hub.pop("2027-01-12T14:30") == ["Due today: Circles (Ava)"]  # missed this morning, still in time


def test_several_at_once_make_one_pop_up(hub):
    classroom("ava", *(work(f"Work {n}", TOMORROW) for n in range(5)), work("Now", TODAY))
    messages(a=mail("Pay the fee.", LATER), b=mail("Sign the waiver."))  # not due yet, and never dated
    assert hub.pop("2027-01-11T16:05") == [
        "Due today: Now (Ava)",
        "Due tomorrow: Work 0 (Ava), Work 1 (Ava), Work 2 (Ava) and 2 more",
    ]


def test_something_new_in_the_evening_still_pops_up(hub):
    hub.pop("2027-01-11T16:05")
    classroom("ava", work("Circles", TOMORROW), work("Surprise quiz", TOMORROW))
    assert hub.pop("2027-01-11T18:10") == ["Due tomorrow: Surprise quiz (Ava)"]


def test_a_problem_with_alerts_never_stops_the_updates(hub, monkeypatch):
    def broken(*a):
        raise OSError

    monkeypatch.setattr(app, "show_alerts", broken)
    monkeypatch.setattr(app.time, "sleep", lambda s: 1 / 0)
    with pytest.raises(ZeroDivisionError):
        app.keep_updated()
    assert hub.updates == [("--if-stale",)]


def test_without_a_family_there_is_nothing_to_show(hub):
    (hub.home / "family.json").unlink()
    assert hub.pop("2027-01-11T16:05") == []


def test_windows_gets_the_message_beside_the_script(monkeypatch):
    ran = []
    monkeypatch.setattr(notify.appdir, "TESTING", False)
    monkeypatch.setattr(notify.appdir, "WINDOWS", True)
    monkeypatch.setattr(notify, "_name_for_windows", lambda: None)
    monkeypatch.setattr(notify.subprocess, "run", lambda args, **k: ran.append((args, k)))
    notify.notify('Due tomorrow: "Café"; quit')
    ((args, options),) = ran
    assert args[0].endswith("powershell.exe") and "quit" not in " ".join(args) and '"' not in args[-1]
    assert options["env"]["FAMILY_HUB_MESSAGE"] == 'Due tomorrow: "Café"; quit' and "creationflags" in options


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows can show one")
def test_windows_accepts_the_pop_up():
    notify._name_for_windows()
    try:
        done = notify._windows("A test of Family School Hub")
        assert done.returncode == 0, done.stderr
    finally:
        notify.forget()
