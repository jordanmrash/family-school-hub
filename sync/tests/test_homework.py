"""Homework marks, homework typed in by hand, and the student view, through the app's own server."""

import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import pytest

import household
import view
from runstate import CHICAGO
from store.local import Local
from tests.test_household import FAMILY
from tests.test_server import site  # noqa: F401 (a fixture)

STATE = {"profile": {"name": "Ava"}, "courses": []}


@pytest.fixture
def hub(site):  # noqa: F811
    household.save(FAMILY, site.home / "family.json")
    for kid in ("ava", "ben"):
        Local().write(kid, "meta", {"current_state": STATE})
    Local().write("parents", "messages", {"m": {"student": "ava", "summary": "Private to parents"}})

    def post(path, **body):
        code, text = site.call(path, body)
        return code, json.loads(text)

    site.post, site.data = post, lambda: json.loads(site.call("/api/data")[1])
    return site


def test_a_mark_is_kept_and_can_be_undone(hub):
    assert hub.data()["students"]["ava"]["homework"] == {"marks": {}, "added": {}}
    code, reply = hub.post("/api/homework", student="ava", key="sky-1", status="turned_in")
    mark = {"status": "turned_in", "by": "a parent", "at": datetime.now(CHICAGO).date().isoformat()}
    assert code == 200 and reply == {"homework": {"marks": {"sky-1": mark}, "added": {}}, "alerts": []}
    assert hub.data()["students"]["ava"]["homework"] == reply["homework"]
    assert hub.data()["students"]["ben"]["homework"]["marks"] == {}
    assert hub.post("/api/homework", student="ava", key="sky-1", status="todo")[1]["homework"]["marks"] == {}


@pytest.mark.parametrize(
    "bad",
    [
        {"student": "zoe"},
        {"student": "parents"},
        {"student": None},
        {"status": "graded"},
        {"status": None},
        {"status": []},
        {"key": ""},
        {"key": 5},
        {"key": "k" * 401},
    ],
)
def test_a_wrong_mark_is_refused(hub, bad):
    code, reply = hub.post("/api/homework", **({"student": "ava", "key": "k", "status": "done"} | bad))
    assert code == 400 and reply["error"] and hub.data()["students"]["ava"]["homework"]["marks"] == {}


def test_homework_typed_in_by_hand(hub):
    code, reply = hub.post(
        "/api/homework/add", student="ava", title="  Study for quiz ", course="Spanish 2", due="2027-01-06"
    )
    ((key, item),) = reply["homework"]["added"].items()
    assert code == 200 and item == {
        "title": "Study for quiz",
        "course": "Spanish 2",
        "due": "2027-01-06",
        "by": "a parent",
    }
    assert hub.post("/api/homework/add", student="ava", title="Read", course="", due=None)[0] == 200
    hub.post("/api/homework", student="ava", key=f"h:{key}", status="done")
    left = hub.post("/api/homework/remove", student="ava", id=key)[1]["homework"]
    assert [i["title"] for i in left["added"].values()] == ["Read"] and left["marks"] == {}


@pytest.mark.parametrize(
    "bad",
    [
        {"title": " "},
        {"title": None},
        {"title": "t" * 201},
        {"due": "2027-02-30"},
        {"due": "soon"},
        {"due": 5},
        {"course": None},
        {"course": "c" * 101},
        {"student": "zoe"},
    ],
)
def test_wrong_homework_is_refused(hub, bad):
    code, reply = hub.post(
        "/api/homework/add", **({"student": "ava", "title": "T", "course": "Art", "due": None} | bad)
    )
    assert code == 400 and reply["error"] and hub.data()["students"]["ava"]["homework"]["added"] == {}


def test_changes_at_the_same_moment_are_all_kept(hub):
    with ThreadPoolExecutor(12) as pool:
        codes = list(
            pool.map(lambda n: hub.post("/api/homework", student="ava", key=f"k{n}", status="done")[0], range(40))
        )
        codes += list(
            pool.map(
                lambda n: hub.post("/api/homework/add", student="ava", title=f"t{n}", course="", due=None)[0], range(20)
            )
        )
    kept = hub.data()["students"]["ava"]["homework"]
    assert set(codes) == {200} and len(kept["marks"]) == 40 and len(kept["added"]) == 20


def test_the_student_view_shows_one_student_and_nothing_of_the_parents(hub):
    before = hub.data()
    assert (
        before["view"] == {"student": None, "pin": False}
        and before["mail"]["messages"]
        and set(before["students"]) == {"ava", "ben"}
    )
    assert hub.post("/api/view", student="ava")[0] == 200
    data = hub.data()
    assert data["view"] == {"student": "ava", "pin": False} and list(data["students"]) == ["ava"]
    assert data["mail"]["messages"] == [] and data["mail"]["summaries"] is False and "family" not in data["mail"]
    assert (
        data["problems"] == []
        and data["waiting"] == []
        and data["checklist"] == {"guides": [], "done": [], "hidden": True}
    )
    setup = json.loads(hub.call("/api/setup")[1])
    assert setup == {"settings": {}, "saved": [], "updating": False, "builtin": False, "schools": []}
    everything = hub.call("/api/data")[1] + hub.call("/api/setup")[1]
    assert "Private to parents" not in everything and FAMILY["gmail"] not in everything


def test_the_student_view_cannot_change_anything_but_homework(hub):
    hub.post("/api/view", student="ava")
    saved = (hub.home / "family.json").read_text()
    for path in (
        "/api/connect",
        "/api/finish",
        "/api/remove",
        "/api/guide",
        "/api/updates",
        "/api/checklist",
        "/api/pin",
    ):
        code, reply = hub.post(path, confirm="remove", updates="manual", done=[], hidden=True, pin="1234")
        assert code == 403 and "parent view" in reply["error"], path
    assert hub.call("/api/hardware")[0] == 403 and (hub.home / "family.json").read_text() == saved
    assert hub.post("/api/homework", student="ben", key="k", status="done")[0] == 400
    assert hub.post("/api/view", student="ben")[0] == 400 and view.student() == "ava"
    assert hub.post("/api/homework", student="ava", key="k", status="done")[1]["homework"]["marks"]["k"]["by"] == "Ava"
    (item,) = hub.post("/api/homework/add", student="ava", title="Read", course="", due=None)[1]["homework"][
        "added"
    ].values()
    assert item["by"] == "Ava" and hub.post("/api/update")[0] == 200


def test_leaving_the_student_view(hub):
    hub.post("/api/view", student="ava")
    assert hub.post("/api/view", student=None)[0] == 200 and hub.data()["view"]["student"] is None
    assert hub.post("/api/pin", pin="4821")[0] == 200 and hub.data()["view"] == {"student": None, "pin": True}
    assert "4821" not in (hub.home / "view.json").read_text()
    hub.post("/api/view", student="ava")
    for wrong in ({}, {"pin": "1111"}, {"pin": 4821}, {"pin": None}):
        assert hub.post("/api/view", student=None, **wrong)[0] == 400 and hub.data()["view"]["student"] == "ava"
    assert hub.post("/api/view", student=None, pin="4821")[0] == 200 and hub.data()["mail"]["messages"]
    assert hub.post("/api/pin", pin=None)[0] == 200 and hub.data()["view"]["pin"] is False


def test_guessing_the_pin_is_slowed_down(hub, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(view, "monotonic", lambda: clock[0])
    hub.post("/api/pin", pin="4821")
    hub.post("/api/view", student="ava")
    for _ in range(5):
        hub.post("/api/view", student=None, pin="0000")
    code, reply = hub.post("/api/view", student=None, pin="4821")
    assert code == 400 and "minute" in reply["error"]
    clock[0] += 61
    assert hub.post("/api/view", student=None, pin="4821")[0] == 200


@pytest.mark.parametrize("bad", ["123", "123456789", "12a4", "", 1234, "１２３４", [1]])
def test_a_pin_is_four_to_eight_digits(hub, bad):
    assert hub.post("/api/pin", pin=bad)[0] == 400 and hub.data()["view"]["pin"] is False


def test_who_can_be_shown(hub):
    for nobody in ("zoe", "parents", 5, [], ""):
        assert hub.post("/api/view", student=nobody)[0] == 400 and hub.data()["view"]["student"] is None
    Local().write("ben", "meta", {"current_state": None})
    assert hub.post("/api/view", student="ben")[0] == 400  # no grades yet, so there is no page to show


def test_a_damaged_file_opens_the_parent_view(hub):
    (hub.home / "view.json").write_text("{not json")
    assert hub.data()["view"] == {"student": None, "pin": False} and hub.post("/api/view", student="ava")[0] == 200
    (hub.home / "view.json").write_text('{"student": "gone", "pin": null}')
    assert hub.data()["view"]["student"] is None and len(hub.data()["students"]) == 2


@pytest.mark.parametrize(
    "text", ["[]", "5", '{"student": ["ava"], "pin": 5}', '{"student": null, "pin": {}}', '{"student": {"a": 1}}']
)
def test_a_file_with_the_wrong_things_in_it_opens_the_parent_view(hub, text):
    (hub.home / "view.json").write_text(text)
    assert hub.data()["view"] == {"student": None, "pin": False}


def test_five_new_tries_after_the_wait(hub, monkeypatch):
    clock = [1000.0]
    monkeypatch.setattr(view, "monotonic", lambda: clock[0])
    hub.post("/api/pin", pin="4821")
    hub.post("/api/view", student="ava")
    for _ in range(5):
        hub.post("/api/view", student=None, pin="0000")
    clock[0] += 61
    assert "isn’t right" in hub.post("/api/view", student=None, pin="0000")[1]["error"]
    assert hub.post("/api/view", student=None, pin="4821")[0] == 200


def test_guessing_all_at_once_does_not_get_more_tries(hub):
    hub.post("/api/pin", pin="4821")
    hub.post("/api/view", student="ava")
    with ThreadPoolExecutor(5) as pool:
        said = list(pool.map(lambda n: hub.post("/api/view", student=None, pin=f"00{n:02}")[1]["error"], range(15)))
    assert sum("isn’t right" in s for s in said) == 5
    view.tries.clear()


def test_a_student_page_that_lost_its_grades_never_shows_the_parents_side(hub):
    hub.post("/api/view", student="ava")
    Local().write("ava", "meta", {"current_state": None})
    data = hub.data()
    assert data["students"] == {} and data["mail"]["messages"] == [] and data["view"]["student"] == "ava"


def test_a_class_name_that_is_too_long_is_not_called_a_wrong_date(hub):
    assert "date" not in hub.post("/api/homework/add", student="ava", title="T", course="c" * 101, due=None)[1]["error"]
