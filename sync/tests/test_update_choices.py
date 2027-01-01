"""How often the app updates, changing it from the dashboard, and stopping an update that is in the way."""

import json
import subprocess
import sys
from datetime import datetime

import pytest

import household
import server
from runstate import CHICAGO, RunState
from tests.test_server import SMALL, site  # noqa: F401 (a fixture)

TIMES = {
    "manual": [],
    "daily": ["18:00"],
    "twice": ["08:00", "18:00"],
    "often": ["06:00", "10:00", "14:00", "18:00", "22:00"],
}


def at(text):
    return datetime.fromisoformat(f"2026-12-{text}").replace(tzinfo=CHICAGO)


@pytest.fixture
def runs(tmp_path):
    return lambda choice: RunState(tmp_path / "runs.json", TIMES[choice])


@pytest.mark.parametrize("choice", TIMES)
def test_each_choice_has_its_times(choice):
    assert household.build(SMALL | {"updates": choice})[1]["run_at"] == TIMES[choice]


def test_old_settings_mean_twice_a_day_and_unknown_choices_are_refused():
    assert "updates" not in SMALL and household.build(SMALL)[1]["run_at"] == TIMES["twice"]
    for wrong in ("hourly", "", None, [], 5):
        with pytest.raises(household.SetupError):
            household.build(SMALL | {"updates": wrong})


def test_manual_never_runs_by_itself_and_can_be_recorded(runs):
    state = runs("manual")
    assert not state.due("gmail", at("14T18:30"))
    state.record("gmail", at("14T18:30"), ok=False)
    state.record("gmail", at("14T18:40"), ok=True)
    assert not state.due("gmail", at("20T18:30"))


@pytest.mark.parametrize("choice, moments", [("daily", "18"), ("twice", "08 18"), ("often", "06 10 14 18 22")])
def test_each_time_runs_once(runs, choice, moments):
    state, ran = runs(choice), []
    state.record("gmail", at("13T23:00"), ok=True)
    for hour in range(24):
        if state.due("gmail", at(f"14T{hour:02}:05")):
            ran.append(f"{hour:02}")
            state.record("gmail", at(f"14T{hour:02}:06"), ok=True)
    assert ran == moments.split()


@pytest.mark.parametrize(
    "before, after, due",
    [
        ("twice", "daily", False),
        ("often", "daily", False),
        ("often", "twice", False),
        ("manual", "twice", False),
        ("manual", "often", False),
        ("twice", "manual", False),
        ("daily", "twice", True),
        ("daily", "often", True),
    ],
)
def test_switching_only_updates_if_a_time_was_missed(runs, before, after, due):
    """The last good update was at 11 AM, and the choice is changed at 1 PM. Once a day last ran for yesterday's 6 PM."""
    runs(before).record("gmail", at("14T11:00"), ok=True)
    assert runs(after).due("gmail", at("14T13:00")) is due


def test_failures_still_get_three_tries_for_each_time(runs):
    state = runs("often")
    for minute in (0, 10, 20):
        assert state.due("gmail", at(f"14T10:{minute:02}"))
        state.record("gmail", at(f"14T10:{minute:02}"), ok=False)
    assert not state.due("gmail", at("14T10:30")) and state.due("gmail", at("14T14:00"))


def test_a_clock_that_was_wrong_does_not_stop_updates(runs):
    runs("twice").record("gmail", at("30T18:30"), ok=True)
    assert runs("twice").due("gmail", at("14T18:30"))


def test_the_choice_can_be_changed_from_the_dashboard(site):  # noqa: F811
    site.saved["gmail"] = "p"
    site.call("/api/finish", {"settings": SMALL})
    assert site.call("/api/updates", {"updates": "manual"})[0] == 200
    saved = json.loads(household.PATH.read_text(encoding="utf-8"))
    assert saved == SMALL | {"updates": "manual"}
    assert json.loads(site.call("/api/data")[1])["updates"] == "manual"
    assert len(site.updates) == 1  # changing the choice doesn't start an update; finishing setup did
    assert site.call("/api/updates", {"updates": "hourly"})[0] == 400
    assert json.loads(household.PATH.read_text(encoding="utf-8")) == saved


def test_old_settings_show_as_twice_a_day(site):  # noqa: F811
    site.saved["gmail"] = "p"
    site.call("/api/finish", {"settings": SMALL})
    assert json.loads(site.call("/api/data")[1])["updates"] == "twice"


@pytest.fixture
def long_update():
    """An update that would take minutes. The built-in AI can take hours."""
    process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(100)"])
    server.updater.process = process
    yield process
    process.kill()
    process.wait()
    server.updater.process = None


def test_new_settings_do_not_wait_for_a_running_update(site, long_update):  # noqa: F811
    site.saved["gmail"] = "p"
    assert site.call("/api/finish", {"settings": SMALL})[0] == 200
    assert long_update.poll() is not None and len(site.updates) == 1


def test_removing_everything_does_not_wait_for_a_running_update(site, long_update):  # noqa: F811
    site.saved["gmail"] = "p"
    assert site.call("/api/remove", {})[0] == 400 and long_update.poll() is None  # not confirmed: nothing stops
    assert site.call("/api/remove", {"confirm": "remove"})[0] == 200
    assert long_update.poll() is not None and not site.saved


def test_refresh_does_not_start_a_second_update(monkeypatch, long_update):
    monkeypatch.setattr(server.subprocess, "Popen", lambda *args, **more: pytest.fail("a second update was started"))
    server.updater.start()


# A family's own times
@pytest.mark.parametrize(
    "times",
    [
        ["07:00"],
        ["06:30", "15:30"],
        ["00:00", "22:00"],
        ["18:00", "08:00"],
        ["05:00", "08:00", "11:00", "14:00", "17:00"],
    ],
)
def test_a_family_can_choose_its_own_times(times):
    assert household.build(SMALL | {"updates": times})[1]["run_at"] == sorted(times)


@pytest.mark.parametrize(
    "times",
    [
        [],
        ["7:00"],
        ["25:00"],
        ["07:60"],
        ["07:00:00"],
        ["07:00+05:00"],
        [7],
        [None],
        [["07:00"]],
        {"07:00": 1},
        ["07:00", "07:00"],
        ["07:00", "08:59"],
        ["23:00", "00:30"],
        ["00:00", "04:00", "08:00", "12:00", "16:00", "20:00"],
    ],
)
def test_times_that_are_wrong_or_too_close_are_refused(times):
    with pytest.raises(household.SetupError, match="2 hours apart"):
        household.build(SMALL | {"updates": times})


def test_own_times_are_followed(tmp_path):
    state = RunState(tmp_path / "runs.json", household.build(SMALL | {"updates": ["15:30", "06:30"]})[1]["run_at"])
    state.record("gmail", at("14T06:40"), ok=True)
    assert not state.due("gmail", at("14T15:29")) and state.due("gmail", at("14T15:31"))
    state.record("gmail", at("14T15:35"), ok=True)
    assert not state.due("gmail", at("15T06:29")) and state.due("gmail", at("15T06:31"))


def test_own_times_are_kept_and_shown(site):  # noqa: F811
    household.save(SMALL, site.home / "family.json")
    assert site.call("/api/updates", {"updates": ["06:30", "15:30"]})[0] == 200
    assert json.loads(site.call("/api/data")[1])["updates"] == ["06:30", "15:30"]
    code, reply = site.call("/api/updates", {"updates": ["06:30", "07:30"]})
    assert (
        code == 400
        and "2 hours apart" in reply
        and json.loads(site.call("/api/data")[1])["updates"] == ["06:30", "15:30"]
    )
