"""Updates survive a computer that sleeps, and a family always learns what is wrong and what to do."""

import json
import time
from datetime import datetime, timedelta

import pytest

import household
import main
import notify
import server
from runstate import CHICAGO, RunState
from store.local import Local
from tests.test_household import FAMILY
from tests.test_pipeline import NAMES, FakeStore
from tests.test_server import site  # noqa: F401 (a fixture)

NOW = datetime(2026, 12, 13, 18, 30, tzinfo=CHICAGO)
SLEPT = "The computer went to sleep during the update"
at = lambda minutes: NOW + timedelta(minutes=minutes)


@pytest.fixture
def state(tmp_path):
    return RunState(tmp_path / "runs.json", ["08:00", "18:00"])


@pytest.fixture
def told(monkeypatch):
    out = []
    monkeypatch.setattr(main, "notify", out.append)
    return out


@pytest.fixture
def clock(monkeypatch):
    """Pretend total of seconds this computer has been asleep."""
    asleep = [100.0]
    monkeypatch.setattr(main, "time_asleep", lambda: asleep[0])
    return asleep


# Sleep


def test_only_the_source_that_sleep_interrupted_is_free_to_retry(state, monkeypatch, clock, told):
    def slept(*args):
        clock[0] += 900
        raise TimeoutError

    def broken(*args):
        raise ValueError

    monkeypatch.setitem(main.SOURCES, "skyward", slept)
    monkeypatch.setitem(main.SOURCES, "gmail", broken)
    for _ in range(3):
        results = main.sync(FakeStore(), ["skyward", "gmail"], NAMES, {}, NOW, state)
    assert results == {"skyward": SLEPT, "gmail": "ValueError"}
    assert state.due("skyward", NOW) and not state.due("gmail", NOW)
    assert told == ["School email could not update."]


def test_sleep_while_saving_is_free_to_retry(state, monkeypatch, clock, told):
    class Broken(FakeStore):
        def write(self, *args):
            clock[0] += 900
            raise ConnectionError

    monkeypatch.setitem(main.SOURCES, "gmail", lambda *a: None)
    for _ in range(3):
        with pytest.raises(ConnectionError):
            main.sync(Broken(), ["gmail"], NAMES, {}, NOW, state)
    assert state.due("gmail", NOW)


def test_an_update_that_finishes_despite_sleep_counts(state, monkeypatch, clock, told):
    monkeypatch.setitem(main.SOURCES, "gmail", lambda *a: clock.__setitem__(0, clock[0] + 900))
    assert main.sync(FakeStore(), ["gmail"], NAMES, {}, NOW, state) == {"gmail": None}
    assert not state.due("gmail", NOW) and not told


def test_a_rejected_password_is_final_even_if_the_computer_slept(state, monkeypatch, clock, told):
    def rejected(*args):
        clock[0] += 900
        raise main.skyward.AuthFailed("no")

    monkeypatch.setitem(main.SOURCES, "skyward", rejected)
    main.sync(FakeStore(), ["skyward"], NAMES, {}, NOW, state)
    assert not state.due("skyward", NOW) and len(told) == 1


def test_a_computer_that_keeps_falling_asleep_does_not_retry_forever(state):
    for _ in range(RunState.MAX_INTERRUPTED + RunState.MAX_ATTEMPTS):
        assert state.due("skyward", at(5))
        state.record("skyward", at(5), ok=False, slept=True)
    assert not state.due("skyward", at(30)) and state.due("skyward", NOW + timedelta(days=1))


def test_tries_are_spaced_out(state, monkeypatch):
    monkeypatch.setattr(main, "online", lambda: True)
    monkeypatch.setattr(main, "awake", lambda: True)
    state.record("gmail", NOW, ok=False)
    assert main.names_to_run(state, ["gmail", "skyward"], at(20)) == ["skyward"]
    assert main.names_to_run(state, ["gmail", "skyward"], at(25)) == ["gmail", "skyward"]


def test_a_new_scheduled_time_does_not_wait_for_the_last_try(state):
    state.record("gmail", datetime(2026, 12, 14, 17, 50, tzinfo=CHICAGO), ok=False)
    assert state.rested("gmail", datetime(2026, 12, 14, 18, 0, tzinfo=CHICAGO))


def test_a_clock_set_back_does_not_block_updates(state):
    state.record("gmail", at(300), ok=False)
    assert state.rested("gmail", NOW)


def test_only_skyward_waits_for_a_half_awake_mac_and_no_try_is_used(state, monkeypatch):
    monkeypatch.setattr(main, "online", lambda: True)
    monkeypatch.setattr(main, "awake", lambda: False)
    assert main.names_to_run(state, ["gmail", "skyward"], NOW) == ["gmail"]
    monkeypatch.setattr(main, "awake", lambda: True)
    assert main.names_to_run(state, ["gmail", "skyward"], NOW) == ["gmail", "skyward"]


AWAKE, HALF_AWAKE = (
    "Current System Capabilities are: CPU Graphics Audio Network \n",
    "Current System Capabilities are: CPU Network \n",
)
PLUGGED_IN, BATTERY = "Now drawing from 'AC Power'\n", "Now drawing from 'Battery Power'\n"


@pytest.mark.parametrize(
    "power, system, ready",
    [
        (BATTERY, AWAKE, True),
        (PLUGGED_IN, HALF_AWAKE, True),
        (BATTERY, HALF_AWAKE, False),
        ("", HALF_AWAKE, True),
        (BATTERY, "", True),
    ],
)
def test_awake_means_plugged_in_or_really_in_use(monkeypatch, power, system, ready):
    monkeypatch.setattr(main.appdir, "WINDOWS", False)
    monkeypatch.setattr(main, "pmset", {"batt": power, "systemstate": system}.get)
    assert main.awake() is ready


def test_windows_never_asks_pmset(monkeypatch):
    monkeypatch.setattr(main.appdir, "WINDOWS", True)
    monkeypatch.setattr(main, "pmset", lambda topic: pytest.fail("there is no pmset on Windows"))
    assert main.awake() is True


def test_time_asleep_is_a_steady_total():
    """On the real computer running this test, Mac or Windows."""
    first = main.time_asleep()
    time.sleep(0.1)
    assert first >= -1 and abs(main.time_asleep() - first) < 0.09


# Telling the family


def test_a_try_that_will_be_repeated_tells_nobody(state, monkeypatch, clock, told):
    monkeypatch.setitem(main.SOURCES, "gmail", lambda *a: 1 / 0)
    main.sync(FakeStore(), ["gmail"], NAMES, {}, NOW, state)
    assert told == []


def test_a_family_that_only_presses_refresh_is_not_sent_notices(tmp_path, monkeypatch, clock, told):
    monkeypatch.setitem(main.SOURCES, "gmail", lambda *a: 1 / 0)
    main.sync(FakeStore(), ["gmail"], NAMES, {}, NOW, RunState(tmp_path / "runs.json", []))
    assert told == []  # they're looking at the page, which says it


def test_notices_reach_the_mac_safely(monkeypatch):
    ran = []
    monkeypatch.setattr(notify.appdir, "TESTING", False)
    monkeypatch.setattr(notify.appdir, "WINDOWS", False)
    monkeypatch.setattr(notify.subprocess, "run", lambda args, **k: ran.append(args))
    notify.notify('Gmail" & quit')
    assert (
        ran[0][0] == "/usr/bin/osascript" and ran[0][-1] == 'Gmail" & quit' and "quit" not in ran[0][2]
    )  # passed beside the script, never inside it

    def broken(*a, **k):
        raise OSError

    monkeypatch.setattr(notify.subprocess, "run", broken)
    notify.notify("still fine")


def test_a_try_out_copy_sends_no_notices(monkeypatch):
    monkeypatch.setattr(notify.appdir, "TESTING", True)
    monkeypatch.setattr(notify.appdir, "WINDOWS", False)
    monkeypatch.setattr(notify.subprocess, "run", lambda *a, **k: pytest.fail("sent"))
    notify.notify("hello")


# Skyward can wait


def test_setup_can_finish_before_skyward_is_connected(site):  # noqa: F811
    site.saved["gmail"] = "p"
    code, _ = site.call("/api/finish", {"settings": FAMILY | {"summaries": False}})
    assert code == 200 and site.updates


def test_a_missing_skyward_sign_in_says_what_to_do_and_sends_no_notice(state, monkeypatch, clock, told):
    def none(name):
        raise main.keychain.SecretUnavailable("nothing saved")

    monkeypatch.setattr(main.keychain, "load", none)
    monkeypatch.setattr(main.skyward, "fetch", lambda *a: pytest.fail("tried to sign in"))
    kids = {"ava": NAMES["ava"]} if "ava" in NAMES else household.build(FAMILY)[0]
    results = main.sync(FakeStore(), ["skyward"], kids, {}, NOW, state)
    assert "’s Skyward isn’t connected yet" in results["skyward"] and "Settings" in results["skyward"]
    assert not state.due("skyward", NOW) and told == []


def test_the_page_is_told_what_is_wrong_and_who_is_waiting(site):  # noqa: F811
    site.saved["skyward-ava"] = "s"
    household.save(FAMILY | {"summaries": False})
    store, stamp = Local(), NOW.isoformat()
    entry = lambda error: {"lastAttempt": stamp, "lastSuccess": None, "error": error, "stale": error is not None}
    for kid in ("ava", "ben"):
        store.write(
            kid,
            "meta",
            {"sync_status": {"sources": {"gmail": entry("Gmail could not be reached"), "calendar": entry(None)}}},
        )
    hub = json.loads(site.call("/api/data")[1])
    text = "School email could not update: Gmail could not be reached."
    assert hub["problems"] == [
        {"source": "gmail", "text": f"{text} The app will try again by itself."}
    ]  # once, not once per kid
    runs = RunState(site.home / "runs.json", ["08:00", "18:00"])
    runs.record("gmail", datetime.now(CHICAGO), ok=False, final=True)
    assert json.loads(site.call("/api/data")[1])["problems"] == [
        {"source": "gmail", "text": text}
    ]  # it won't, until the next scheduled time
    waiting = {w["id"]: w for w in hub["waiting"]}
    assert waiting["ava"]["name"] == "Ava" and "Skyward" in waiting["ava"]["text"]
    assert "PowerSchool" in waiting["ben"]["text"] and "email" in waiting["ben"]["text"]
    store.write("ava", "meta", {"current_state": {"profile": {"name": "Ava"}}})
    assert "ava" not in {w["id"] for w in json.loads(site.call("/api/data")[1])["waiting"]}


def test_every_school_email_guide_links_to_the_right_place():
    guides = {g["id"]: g for g in server.guides.for_family({"skyward", "powerschool"}, "pat.doe@example.com")}
    assert guides["powerschool"]["link"] == "https://op97.powerschool.com/public/home.html"
    assert guides["canvas"]["link"] == "https://op97.instructure.com"
    assert guides["skyward_mail"]["link"] == main.skyward.URL
    assert guides["parentsquare"]["link"] == "https://www.parentsquare.com/signin"
    assert guides["classroom"]["link"] == "https://mail.google.com"
    words = json.dumps(guides, ensure_ascii=False)
    assert (
        "next" not in guides["skyward_mail"]["why"] and "later step" not in words
    )  # setup is over when these are shown


# Two kids at a Skyward school


def two_kids(monkeypatch, connected, fetch):
    def load(name):
        if name in connected:
            return "{}"
        raise main.keychain.SecretUnavailable("nothing saved")

    monkeypatch.setattr(main.keychain, "load", load)
    monkeypatch.setattr(main.skyward, "fetch", fetch)
    monkeypatch.setattr(main.pipeline, "save_skyward", lambda *a: None)
    monkeypatch.setattr(
        main,
        "SkywardGuard",
        lambda path: type(
            "Guard", (), {"allowed": lambda s: True, "auth_failed": lambda s: None, "succeeded": lambda s: None}
        )(),
    )
    return {"ava": NAMES["ava"] | {"name": "Ava"}, "max": NAMES["ava"] | {"name": "Max"}}


def test_one_unconnected_kid_does_not_mark_the_others_grades_as_failed(monkeypatch):
    kids = two_kids(monkeypatch, {"skyward-ava"}, lambda *a: {})
    assert main.run_skyward(FakeStore(), kids, {}, NOW) is None


def test_one_unconnected_kid_never_hides_the_others_problem(state, monkeypatch, clock, told):
    def broken(*args):
        raise TimeoutError

    kids = two_kids(monkeypatch, {"skyward-max"}, broken)
    assert main.sync(FakeStore(), ["skyward"], kids, {}, NOW, state) == {"skyward": "TimeoutError"}
    assert state.due("skyward", NOW)  # it will be tried again


def test_the_page_names_each_kid_whose_skyward_is_missing(site):  # noqa: F811
    household.save(FAMILY | {"summaries": False})
    missing = {"source": "skyward", "text": "Ava’s Skyward isn’t connected yet. Add it in Settings."}
    hub = lambda: json.loads(site.call("/api/data")[1])["problems"]
    assert hub() == [missing]
    entry = {"lastAttempt": NOW.isoformat(), "lastSuccess": None, "error": missing["text"], "stale": True}
    Local().write("ava", "meta", {"sync_status": {"sources": {"skyward": entry}}})
    assert hub() == [missing]  # said once
    site.saved["skyward-ava"] = "s"
    assert hub() == []  # connected since that update


def test_a_second_kids_missing_skyward_is_still_named_after_updates(site):  # noqa: F811
    max_ = FAMILY["students"][0] | {"firstName": "Maxine", "nickname": "Max"}
    household.save(FAMILY | {"summaries": False, "students": [FAMILY["students"][0], max_]})
    site.saved["skyward-ava"] = "s"
    entry = {"lastAttempt": NOW.isoformat(), "lastSuccess": NOW.isoformat(), "error": None, "stale": False}
    for kid in ("ava", "max"):
        Local().write(kid, "meta", {"sync_status": {"sources": {"skyward": entry}}})
    hub = json.loads(site.call("/api/data")[1])
    assert [p["text"] for p in hub["problems"]] == ["Max’s Skyward isn’t connected yet. Add it in Settings."]


def test_something_turned_off_is_no_longer_a_problem(site):  # noqa: F811
    entry = {"lastAttempt": NOW.isoformat(), "lastSuccess": None, "error": "The built-in AI is missing", "stale": True}
    site.saved["skyward-ava"] = "s"
    household.save(FAMILY | {"summaries": True, "summarizer": "builtin"})
    Local().write("parents", "meta", {"sync_status": {"sources": {"summaries": entry, "family": entry}}})
    texts = lambda: [p["source"] for p in json.loads(site.call("/api/data")[1])["problems"]]
    assert texts() == ["summaries"]  # there is no family calendar
    household.save(FAMILY | {"summaries": False})
    assert texts() == []


@pytest.mark.parametrize(
    "error, text",
    [
        ("TimeoutError", "Skyward could not update."),
        (
            "'gmail' is not in Keychain",
            "Skyward could not update: The saved sign-in could not be opened. If this keeps happening, enter it again in Settings.",
        ),
        (
            "'gmail' is not saved on this computer",
            "Skyward could not update: The saved sign-in could not be opened. If this keeps happening, enter it again in Settings.",
        ),
        ("Skyward did not open", "Skyward could not update: Skyward did not open."),
        ("Check the address.", "Skyward could not update: Check the address."),
    ],
)
def test_errors_are_explained_in_words(error, text):
    assert notify.explain("skyward", error) == text


def test_a_failed_save_is_not_silent(state, monkeypatch, clock, told):
    class Broken(FakeStore):
        def write(self, *args):
            raise OSError

    monkeypatch.setitem(main.SOURCES, "gmail", lambda *a: None)
    for _ in range(3):
        with pytest.raises(OSError):
            main.sync(Broken(), ["gmail"], NAMES, {}, NOW, state)
    assert told == ["School email could not update: It could not be saved on this computer."]


# An update that gets stuck


def stuck(state, monkeypatch, tries, before=100.0):
    monkeypatch.setattr(main.os, "_exit", lambda code: None)
    store = Local()
    for _ in range(tries):
        main.give_up(state, ["skyward"], NOW, household.build(FAMILY)[0], store, before)
    return store.get("ava", "meta", "sync_status")["sources"]["skyward"]["error"]


def test_a_stuck_update_says_so_and_stops_trying(site, state, monkeypatch, clock, told):  # noqa: F811
    assert stuck(state, monkeypatch, 3) == "It took too long and was stopped"
    assert not state.due("skyward", NOW) and told == ["Skyward could not update: It took too long and was stopped."]


def test_an_update_stuck_because_of_sleep_is_free_to_retry(site, state, monkeypatch, clock, told):  # noqa: F811
    clock[0] += 900
    assert stuck(state, monkeypatch, 3) == SLEPT and state.due("skyward", NOW) and not told


def test_a_stuck_update_always_ends(state, monkeypatch, clock):
    ended = []
    monkeypatch.setattr(main.os, "_exit", ended.append)
    monkeypatch.setattr(main.pipeline, "save_status", lambda *a: 1 / 0)
    main.give_up(state, ["skyward"], NOW, {}, None, 100.0)
    assert ended == [1]


# Fixing it in Settings


def connect(site, monkeypatch):  # noqa: F811
    monkeypatch.setattr(server.skyward, "check", lambda *a: None)
    monkeypatch.setattr(server.updater, "stop", lambda: None)
    assert (
        site.call(
            "/api/connect", {"kind": "skyward", "student": "ava", "username": "u", "password": "p", "settings": FAMILY}
        )[0]
        == 200
    )


def test_a_new_sign_in_is_used_right_away(site, monkeypatch):  # noqa: F811
    household.save(FAMILY | {"summaries": False})
    connect(site, monkeypatch)
    assert len(site.updates) == 1


def test_connecting_during_setup_starts_nothing_yet(site, monkeypatch):  # noqa: F811
    connect(site, monkeypatch)
    household.save(FAMILY | {"summaries": False, "students": FAMILY["students"][1:]})  # Ava isn't saved yet
    connect(site, monkeypatch)
    assert not site.updates
