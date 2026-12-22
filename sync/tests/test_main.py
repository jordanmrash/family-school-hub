from datetime import datetime

import pytest

import main
from runstate import CHICAGO, RunState
from tests.test_pipeline import NAMES, FakeStore

NOW = datetime(2026, 12, 13, 18, 30, tzinfo=CHICAGO)


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(main, "notify", lambda message: None)
    return RunState(tmp_path / "runs.json", ["18:30"])


def test_day_is_not_done_if_the_final_save_fails(state, monkeypatch):
    class Broken(FakeStore):
        def write(self, *args):
            raise ConnectionError
    monkeypatch.setitem(main.SOURCES, "gmail", lambda *a: None)
    with pytest.raises(ConnectionError):
        main.sync(Broken(), ["gmail"], NAMES, {}, NOW, state)
    assert state.due("gmail", NOW)


def test_one_failed_source_does_not_stop_the_other(state, monkeypatch):
    def boom(*args):
        raise ValueError("private text")
    monkeypatch.setitem(main.SOURCES, "gmail", boom)
    monkeypatch.setitem(main.SOURCES, "skyward", lambda *a: None)
    results = main.sync(FakeStore(), ["gmail", "skyward"], NAMES, {}, NOW, state)
    assert results == {"gmail": "ValueError", "skyward": None}
    assert state.due("gmail", NOW) and not state.due("skyward", NOW)


def test_no_internet_waits_without_using_a_try(tmp_path, monkeypatch):
    state = RunState(tmp_path / "runs.json", ["08:00"])
    monkeypatch.setattr(main, "online", lambda: False)
    assert main.names_to_run(state, ["gmail"], NOW) == []
    assert state.due("gmail", NOW) and not (tmp_path / "runs.json").exists()
    monkeypatch.setattr(main, "online", lambda: True)
    assert main.names_to_run(state, ["gmail"], NOW) == ["gmail"]


def test_nothing_due_does_not_touch_the_network(tmp_path, monkeypatch):
    state = RunState(tmp_path / "runs.json", ["08:00"])
    state.record("gmail", NOW, ok=True)
    monkeypatch.setattr(main, "online", lambda: pytest.fail("checked the network"))
    assert main.names_to_run(state, ["gmail"], NOW) == []
