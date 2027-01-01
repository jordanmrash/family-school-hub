"""Whole updates with the built-in AI: grades first, then emails, and nothing lost when the engine stops."""

import sys
import threading

import pytest

import household
import main
from llm import builtin, runner
from sources.gmail import Email
from tests.test_pipeline import FakeStore
from tests.test_summaries import GOOD, NOW

KIDS = {
    "ava": {
        "name": "Ava",
        "alsoCalled": [],
        "grade": 10,
        "described": "Example School",
        "system": "oprfhs",
        "portal": "skyward",
        "canvas": None,
    }
}
CONFIG = {
    "summarizer": "builtin",
    "gmail": "pat@example.com",
    "classroom_forwarders": [],
    "first_run_days": 30,
    "email_days": 7,
    "parents": [{"name": "Pat"}],
    "run_at": ["08:00", "18:00"],
    "summaries": True,
}


class Box:
    """A pretend Gmail with emails that all differ."""

    count, opened, replies = 0, [], []

    def search(self, query):
        return [f"m{i}" for i in range(self.count)]

    def get(self, i):
        return Email(
            i,
            "Jane Doe <jdoe@oprfhs.org>",
            f"Club {i}",
            int(NOW.timestamp() * 1000) - 3600_000,
            f"News number {i}.",
            "",
            "t-" + i,
        )

    def replied(self, *args):
        self.replies.append(args)
        return False

    def close(self):
        pass


class Engine:
    """Each start and each recovery has its own address. `moves` is how many recoveries work."""

    started, moves = 0, 1

    def __enter__(self):
        Engine.started += 1
        self.moved = 0
        self._address()
        return self

    def _address(self):
        self.url, self.key = (
            f"http://127.0.0.1:{9000 + 10 * Engine.started + self.moved}/v1",
            f"key-{Engine.started}-{self.moved}",
        )

    def __exit__(self, *args):
        pass

    def recover(self):
        if self.moved >= self.moves:
            return False
        self.moved += 1
        self._address()
        return True


@pytest.fixture(autouse=True)
def pretend(monkeypatch):
    monkeypatch.setattr(Box, "count", 0)
    monkeypatch.setattr(Box, "opened", [])
    monkeypatch.setattr(Box, "replies", [])
    monkeypatch.setattr(Engine, "started", 0)
    monkeypatch.setattr(Engine, "moves", 1)
    monkeypatch.setattr(builtin, "Engine", Engine)

    def service(config):
        Box.opened.append("gmail")
        return Box()

    monkeypatch.setattr(main.gmail, "service", service)


def answering(monkeypatch, fails):
    """Answer every email, unless fails(mail id, engine key) says the engine is gone. Returns the asks as (mail id, key, address)."""
    asked = []

    def summarize(mail, text, ai):
        asked.append(
            (mail.id, *[value for value in vars(ai).values() if str(value).startswith(("key-", "http://127"))])
        )
        if fails(asked):
            raise runner.ModelUnavailable("engine gone")
        return dict(GOOD)

    monkeypatch.setattr(runner, "summarize", summarize)
    return asked


def test_after_a_recovery_every_later_email_uses_the_new_engine(monkeypatch):
    monkeypatch.setattr(Box, "count", 5)
    store = FakeStore()
    asked = answering(
        monkeypatch, lambda asked: "key-1-0" in asked[-1] and len(asked) > 1
    )  # the first engine dies after one email
    main.run_summaries(store, KIDS, CONFIG, NOW)
    assert len(store.collection("parents", "messages")) == 5
    assert [("key-1-0" in a, "http://127.0.0.1:9011/v1" in a) for a in asked] == [(True, False)] * 2 + [
        (False, True)
    ] * 4


def test_first_run_of_60_emails_cut_off_twice(monkeypatch):
    monkeypatch.setattr(Box, "count", 60)
    monkeypatch.setattr(Engine, "moves", 0)
    store, answered = FakeStore(), []

    def run(limit):
        done = []

        def fails(asked):
            if limit is not None and len(done) >= limit:
                return True
            done.append(asked[-1][0])
            answered.append(asked[-1][0])
            return False

        answering(monkeypatch, fails)
        main.run_summaries(store, KIDS, CONFIG, NOW)

    for limit in (25, 20):
        with pytest.raises(runner.ModelUnavailable):
            run(limit)
    assert len(store.collection("parents", "messages")) == 45
    run(None)
    assert len(store.collection("parents", "messages")) == 60
    assert len(answered) == len(set(answered)) == 60
    assert {entry["attempts"] for entry in store.collection("internal", "ingest_log").values()} == {1}


def test_no_engine_without_waiting_emails_but_replies_are_checked(monkeypatch):
    checked = []
    monkeypatch.setattr(main.summaries, "mark_replies", lambda *args: checked.append(args))
    main.run_summaries(FakeStore(), KIDS, CONFIG, NOW)
    assert Engine.started == 0 and len(checked) == 1


@pytest.mark.parametrize("kind", ["gemini", "own"])
def test_other_ais_never_write_progress(monkeypatch, kind):
    """Only the built-in AI writes summary_progress; Gemini and own AI never do."""
    monkeypatch.setattr(Box, "count", 2)
    monkeypatch.setattr(runner, "ai", lambda config, students: None)  # no key needed
    monkeypatch.setattr(runner, "summarize", lambda mail, text, ai: dict(GOOD))
    store = FakeStore()
    main.run_summaries(store, KIDS, CONFIG | {"summarizer": kind}, NOW)
    assert "summary_progress" not in {k[2] for k in store.docs if k[:2] == ("parents", "meta")}


@pytest.mark.parametrize("kind", ["gemini", "own"])
def test_other_ais_are_set_up_before_gmail_opens(monkeypatch, kind):
    def missing_key(*args):
        assert Box.opened == []
        raise RuntimeError("no key saved")

    monkeypatch.setattr(runner, "ai", missing_key)
    with pytest.raises(RuntimeError, match="no key saved"):
        main.run_summaries(FakeStore(), KIDS, CONFIG | {"summarizer": kind}, NOW)


@pytest.fixture
def update(monkeypatch, tmp_path):
    """Runs main.main() itself. Returns what ran, what was recorded, the time limits and the exit code."""
    import store.local

    monkeypatch.setattr(store.local, "Local", FakeStore)
    monkeypatch.setattr(main, "online", lambda: True, raising=False)
    monkeypatch.setattr(sys, "argv", ["main.py"])

    def run(names, summarizer="builtin", broken=()):
        ran, recorded, limits = [], [], []

        def source(name):
            def go(*args):
                ran.append(name)
                if name in broken:
                    raise RuntimeError("broken")

            return go

        class Timer(threading.Timer):
            def __init__(self, seconds, *args, **more):
                limits.append(seconds)
                super().__init__(seconds, *args, **more)

        monkeypatch.setattr(household, "load", lambda: (KIDS, CONFIG | {"summarizer": summarizer}))
        monkeypatch.setattr(household, "sources", lambda students, config: list(names))
        monkeypatch.setattr(main, "SOURCES", {name: source(name) for name in names})
        monkeypatch.setattr(
            main.RunState, "record", lambda self, name, now, ok, final=False: recorded.append((name, ok))
        )
        monkeypatch.setattr(main.threading, "Timer", Timer)
        return ran, recorded, limits, main.main()

    return run


ALL = ["skyward", "summaries", "gmail"]


def test_grades_first_then_emails_each_recorded_once(update):
    assert update(ALL) == (
        ["skyward", "gmail", "summaries"],
        [("skyward", True), ("gmail", True), ("summaries", True)],
        [15 * 60, 3 * 60 * 60],
        0,
    )


def test_only_summaries_due(update):
    assert update(["summaries"]) == (["summaries"], [("summaries", True)], [3 * 60 * 60], 0)


def test_grades_are_fine_when_summaries_fail(update):
    ran, recorded, _, code = update(ALL, broken=["summaries"])
    assert recorded == [("skyward", True), ("gmail", True), ("summaries", False)] and code == 1


@pytest.mark.parametrize("kind", ["gemini", "own"])
def test_other_ais_keep_one_round_in_the_same_order(update, kind):
    assert update(ALL, kind) == (ALL, [(name, True) for name in ALL], [15 * 60], 0)
