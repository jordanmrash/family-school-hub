"""Local run state, kept outside the repository."""

import json
from datetime import datetime, time, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from appdir import HOME as STATE_DIR


class SkywardGuard:
    """Stops using the saved password after 2 rejected sign-ins in a row, so the account isn't locked."""

    LIMIT = 2

    def __init__(self, path: Path = STATE_DIR / "skyward.json"):
        self.path = path

    def _failures(self) -> int:
        if not self.path.exists():
            return 0
        try:
            return int(json.loads(self.path.read_text())["auth_failures"])
        except (ValueError, KeyError, TypeError):
            return self.LIMIT  # unreadable state: stay safe and don't sign in

    def _write(self, failures: int) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps({"auth_failures": failures}))

    def allowed(self) -> bool:
        return self._failures() < self.LIMIT

    def auth_failed(self) -> None:
        self._write(self._failures() + 1)

    def succeeded(self) -> None:
        self._write(0)

    reset = succeeded


CHICAGO = ZoneInfo("America/Chicago")


def last_target(now: datetime, run_at: list[str]) -> datetime:
    """The most recent scheduled run time, in Chicago time wherever the computer is. With no times, now."""
    if not run_at:
        return now
    local = now.astimezone(CHICAGO)
    times = [
        datetime.combine(local.date() - timedelta(days=back), time.fromisoformat(at), CHICAGO)
        for back in (0, 1)
        for at in run_at
    ]
    return max(t for t in times if t <= local)


class RunState:
    MAX_ATTEMPTS = 3
    MAX_INTERRUPTED = 8
    REST = timedelta(minutes=25)

    def __init__(self, path: Path = STATE_DIR / "runs.json", run_at: tuple | list = ("08:00", "18:00")):
        self.path, self.run_at = path, run_at

    def _read(self) -> dict:
        try:
            return json.loads(self.path.read_text())
        except (OSError, ValueError):
            return {}

    def _attempts(self, source: str, now: datetime) -> dict:
        target, entry = last_target(now, self.run_at), self._read().get(source, {})
        # A later target means the family switched to updating less often: that update still counts. One in the future was a wrong clock.
        if entry.get("target") and target <= datetime.fromisoformat(entry["target"]) <= now:
            return entry
        return {"target": target.isoformat(), "ok": False, "attempts": 0}

    def due(self, source: str, now: datetime) -> bool:
        if not self.run_at:
            return False  # only when someone presses Refresh
        entry = self._attempts(source, now)
        return not entry["ok"] and entry["attempts"] < self.MAX_ATTEMPTS

    def record(self, source: str, now: datetime, ok: bool, final: bool = False, slept: bool = False) -> None:
        entry = self._attempts(source, now)
        entry["ok"] = ok
        entry["tried"] = now.isoformat()
        if not ok and not final and slept and entry.get("interrupted", 0) < self.MAX_INTERRUPTED:
            entry["interrupted"] = entry.get("interrupted", 0) + 1
        else:
            entry["attempts"] = self.MAX_ATTEMPTS if final else entry["attempts"] + 1
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self._read() | {source: entry}))

    def rested(self, source: str, now: datetime) -> bool:
        """Tries are spaced out, however often the computer checks. One in the future was a wrong clock."""
        tried = self._attempts(source, now).get("tried")
        return tried is None or not timedelta(0) <= now - datetime.fromisoformat(tried) < self.REST
