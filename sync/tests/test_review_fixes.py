"""Problems found by the code review of 2026-12-29."""

import io
import subprocess
from datetime import datetime, timedelta

import pytest

import app
import household
import keychain
import main
import server
from llm import runner
from sources import calendars
from tests.test_server import SMALL, site  # noqa: F401

NOW = datetime(2026, 12, 14, 9, tzinfo=main.CHICAGO)


class Store:
    def __init__(self, docs=None):
        self.docs = docs or {}

    def get(self, owner, name, key):
        return self.docs.get((owner, key))

    def write(self, owner, name, docs):
        self.docs |= {(owner, k): v for k, v in docs.items()}


# 1. The built-in AI gets its 10 minutes
@pytest.mark.parametrize("allowed", [180, 600])
def test_each_ai_gets_the_time_it_is_allowed(monkeypatch, allowed):
    seen = []
    monkeypatch.setattr(runner._home, "open", lambda request, timeout: seen.append(timeout) or io.BytesIO(b"{}"))
    ai = runner.Ai("k", "", {}, "http://127.0.0.1:1/v1", 0, ("m",), True, None, {}, allowed)
    runner._ask_own(ai, "chat/completions", {"x": 1})
    runner._ask_own(ai, "models")
    assert seen == [allowed, 10]


# 2. One kid's calendar can't hold up the others
def test_a_broken_calendar_does_not_stop_the_other_kids(monkeypatch):
    def read(feeds, today):
        if feeds == "bad":
            raise calendars.FeedError("The calendar could not be read")
        return [feeds]

    monkeypatch.setattr(calendars, "read", read)
    store = Store()
    with pytest.raises(calendars.FeedError):  # still reported
        main.run_calendar(store, {"ava": {"calendars": "bad"}, "ben": {"calendars": "good"}, "cal": {}}, {}, NOW)
    assert store.docs == {("ben", "calendar"): {"asOf": NOW.isoformat(), "events": ["good"]}}


# 3. Removing the app removes every saved sign-in, or says it couldn't
def test_remove_deletes_every_sign_in_even_with_damaged_settings(site):  # noqa: F811
    site.saved |= {"gmail": "p", "skyward-ava": "s", "canvas-someone-from-before": "c"}
    household.PATH.write_text("{broken")
    assert site.call("/api/remove", {"confirm": "remove"})[0] == 200
    assert not site.saved


def test_remove_says_so_when_a_sign_in_could_not_be_deleted(site, monkeypatch):  # noqa: F811
    site.saved |= {"gmail": "p"}
    assert site.call("/api/finish", {"settings": SMALL})[0] == 200

    def refuse():
        raise keychain.SecretUnavailable("exit 36")

    monkeypatch.setattr(keychain, "delete_all", refuse)
    code, text = site.call("/api/remove", {"confirm": "remove"})
    assert code == 400 and "could not be deleted" in str(text) and "exit 36" not in str(text)
    assert household.PATH.exists()  # nothing else is gone, so the family can try again


def mac_tool(monkeypatch, codes):
    calls, codes = [], iter(codes)

    def run(args, **kwargs):
        calls.append(args)
        code = next(codes)
        if code == "slow":
            raise subprocess.TimeoutExpired(args, 10)
        return subprocess.CompletedProcess(args, code)

    monkeypatch.setattr(keychain, "WINDOWS", False)
    monkeypatch.setattr(keychain.subprocess, "run", run)
    return calls


def test_the_mac_deletes_until_nothing_of_this_app_is_left(monkeypatch):
    calls = mac_tool(monkeypatch, [0, 0, 0, 44])  # 44: no such item
    keychain.delete_all()
    assert (
        calls == [[keychain.SECURITY, "delete-generic-password", "-s", keychain.SERVICE]] * 4
    )  # only ever this app's own


@pytest.mark.parametrize("codes", [[36], [0, 51], ["slow"], [0] * 5000])
def test_the_mac_never_claims_to_have_deleted_what_it_could_not(monkeypatch, codes):
    mac_tool(monkeypatch, codes)
    with pytest.raises(keychain.SecretUnavailable):
        keychain.delete_all()


def test_windows_deletes_every_saved_file(monkeypatch, tmp_path):
    monkeypatch.setattr(keychain, "WINDOWS", True)
    monkeypatch.setattr(keychain, "FOLDER", tmp_path / "secrets")
    keychain.delete_all()  # nothing saved yet is fine
    (tmp_path / "secrets").mkdir()
    for name in ("gmail", "skyward-ava"):
        (tmp_path / "secrets" / f"{name}.bin").write_bytes(b"x")
    keychain.delete_all()
    assert not list(tmp_path.rglob("*.bin"))


@pytest.mark.skipif(keychain.WINDOWS, reason="Mac only")
def test_the_real_keychain_ends_up_empty():
    assert keychain.SERVICE.endswith("-test")  # never the installed app's
    for name in ("pytest-one", "pytest-two"):
        keychain.store(name, "x")
    keychain.delete_all()
    assert not keychain.has("pytest-one") and not keychain.has("pytest-two")


# 5. Classroom emails that were already read aren't downloaded again
def classroom_days(monkeypatch, students, docs):
    asked = []

    class Box:
        def search(self, query):
            asked.append(query)
            return []

        def close(self):
            pass

    monkeypatch.setattr(main.gmail, "service", lambda config: Box())
    main.run_gmail(Store(docs), students, {"email_days": 7, "first_run_days": 30, "classroom_forwarders": []}, NOW)
    return next(q.split("d ")[0] for q in asked if "daily summary for" in q)


def test_classroom_emails_are_read_since_the_last_good_update(monkeypatch):
    kid = {"system": next(iter(main.gmail.SYSTEMS)), "upcoming": "classroom"}
    status = lambda days: {"sources": {"gmail": {"lastSuccess": (NOW - timedelta(days=days)).isoformat()}}}
    read = {"asOf": "2026-12-13", "items": [], "posts": []}
    assert (
        classroom_days(monkeypatch, {"ava": kid}, {("ava", "sync_status"): status(1), ("ava", "classroom"): read})
        == "newer_than:7"
    )
    assert (
        classroom_days(monkeypatch, {"ava": kid}, {("ava", "sync_status"): status(20), ("ava", "classroom"): read})
        == "newer_than:22"
    )
    # the first time, or while a kid's first summary hasn't come yet, look all the way back
    assert classroom_days(monkeypatch, {"ava": kid}, {}) == "newer_than:30"
    assert classroom_days(monkeypatch, {"ava": kid}, {("ava", "sync_status"): status(1)}) == "newer_than:30"
    # a kid whose work comes from somewhere else doesn't cause that
    assert (
        classroom_days(monkeypatch, {"ava": kid | {"upcoming": "canvas"}}, {("ava", "sync_status"): status(1)})
        == "newer_than:7"
    )


# 9. Automatic updates keep going after a failed start
def test_one_failed_start_does_not_end_automatic_updates(monkeypatch):
    class Done(BaseException):
        pass

    started, naps = [], []

    def start(*args):
        started.append(args)
        if len(started) == 1:
            raise OSError("no such program")

    def sleep(seconds):
        naps.append(seconds)
        if len(naps) == 3:
            raise Done

    monkeypatch.setattr(server, "settings", lambda: {"students": []})
    monkeypatch.setattr(server.updater, "start", start)
    monkeypatch.setattr(app.time, "sleep", sleep)
    with pytest.raises(Done):
        app.keep_updated()
    assert started == [("--if-stale",)] * 3 and naps == [app.CHECK_EVERY] * 3


# The installer window shows the Mac app's own instructions, not the zip's
def test_the_installer_has_the_right_instructions():
    package = main.appdir.ROOT / "package"
    window = {"defines": {"here": str(package.parent)}}
    exec((package / "dmg.py").read_text(encoding="utf-8"), window)
    (_, app_name), (source, name) = window["files"]
    assert set(window["icon_locations"]) == {app_name, "Applications", name} and name == "READ ME FIRST.txt"
    with open(source, encoding="utf-8") as note:
        assert "Drag Family School Hub into Applications" in note.read()
