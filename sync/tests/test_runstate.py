from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from runstate import RunState, last_target

CHI = ZoneInfo("America/Chicago")


def at(text, tz=CHI):
    return datetime.fromisoformat(text).replace(tzinfo=tz)


def test_target_is_today_after_run_time_else_yesterday():
    assert last_target(at("2026-12-13T18:30"), ["18:30"]) == at("2026-12-13T18:30")
    assert last_target(at("2026-12-13T18:29"), ["18:30"]) == at("2026-12-12T18:30")


def test_target_ignores_where_the_mac_is():
    assert last_target(at("2026-12-14T01:00", ZoneInfo("Europe/London")), ["18:30"]) == at("2026-12-13T18:30")


@pytest.fixture
def state(tmp_path):
    return RunState(tmp_path / "runs.json", ["18:30"])


def test_runs_once_per_day(state):
    assert state.due("gmail", at("2026-12-13T18:30"))
    state.record("gmail", at("2026-12-13T18:31"), ok=True)
    assert not state.due("gmail", at("2026-12-13T19:00"))
    assert not state.due("gmail", at("2026-12-14T18:00"))
    assert state.due("gmail", at("2026-12-14T18:30"))


def test_failure_is_retried_at_most_three_times(state):
    for minute in (30, 40, 50):
        assert state.due("gmail", at(f"2026-12-13T18:{minute}"))
        state.record("gmail", at(f"2026-12-13T18:{minute}"), ok=False)
    assert not state.due("gmail", at("2026-12-13T19:00"))
    assert state.due("gmail", at("2026-12-14T18:30"))


def test_final_failure_is_not_retried_that_day(state):
    state.record("skyward", at("2026-12-13T18:30"), ok=False, final=True)
    assert not state.due("skyward", at("2026-12-13T19:00"))


def test_damaged_state_file_still_runs(tmp_path):
    (tmp_path / "runs.json").write_text("{oops")
    assert RunState(tmp_path / "runs.json", ["18:30"]).due("gmail", at("2026-12-13T18:30"))


TWICE = ["08:00", "18:00"]


def test_target_is_the_latest_of_several_times():
    for now, target in (
        ("2026-12-14T07:59", "2026-12-13T18:00"),
        ("2026-12-14T08:00", "2026-12-14T08:00"),
        ("2026-12-14T17:59", "2026-12-14T08:00"),
        ("2026-12-14T23:00", "2026-12-14T18:00"),
    ):
        assert last_target(at(now), TWICE) == at(target)
        assert last_target(at(now), TWICE[::-1]) == at(target)


def test_each_time_runs_once(tmp_path):
    state = RunState(tmp_path / "runs.json", TWICE)
    state.record("gmail", at("2026-12-14T08:01"), ok=True)
    assert not state.due("gmail", at("2026-12-14T17:30"))
    assert state.due("gmail", at("2026-12-14T18:00"))


def test_failed_morning_does_not_use_up_the_evening(tmp_path):
    state = RunState(tmp_path / "runs.json", TWICE)
    for minute in ("00", "30", "45"):
        state.record("gmail", at(f"2026-12-14T08:{minute}"), ok=False)
    assert not state.due("gmail", at("2026-12-14T09:00"))
    assert state.due("gmail", at("2026-12-14T18:00"))
