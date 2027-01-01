"""Windows won't replace a file while anything has it open, even for a moment. Saving and reading wait for it."""

import os
import threading
from pathlib import Path

import pytest

import appdir
import household
import view
from store.local import Local
from tests.test_household import FAMILY


@pytest.fixture
def home(tmp_path, monkeypatch):
    monkeypatch.setattr(appdir, "HOME", tmp_path)
    monkeypatch.setattr(household, "PATH", tmp_path / "family.json")
    monkeypatch.setattr(household.load, "__defaults__", (tmp_path / "family.json",))
    household.save(FAMILY, tmp_path / "family.json")
    view.show("ava")
    Local(tmp_path / "data").write("ava", "homework", {"marks": {"a": 1}})
    return tmp_path


SAVES = {
    "data/ava/homework.json": lambda home: Local(home / "data").write("ava", "homework", {"marks": {"b": 2}}),
    "family.json": lambda home: household.save(FAMILY | {"summaries": False}, home / "family.json"),
    "view.json": lambda home: view.show("ben"),
}


@pytest.mark.parametrize("name", SAVES)
def test_saving_waits_while_the_file_is_open_elsewhere(home, monkeypatch, name):
    path, real, blocked = home / name, os.replace, []
    before, reader = path.read_text(encoding="utf-8"), open(path, encoding="utf-8")

    def replace(new, old):  # a Mac allows this, so it follows Windows' rule here
        if Path(old) == path and not reader.closed:
            blocked.append(name)
            raise PermissionError(13, "Access is denied")
        real(new, old)

    monkeypatch.setattr(os, "replace", replace)
    closing = threading.Timer(0.2, reader.close)
    closing.start()
    try:
        SAVES[name](home)
    finally:
        closing.join()
    assert blocked and path.read_text(encoding="utf-8") != before


READS = {
    "homework.json": lambda home: Local(home / "data").get("ava", "homework", "marks") == {"a": 1},
    "family.json": lambda home: "ava" in household.load()[0],
    "view.json": lambda home: view.student() == "ava",  # giving up here would open the parents' side
}


@pytest.mark.parametrize("name", READS)
def test_reading_waits_while_the_file_is_being_replaced(home, monkeypatch, name):
    real, refused = Path.read_text, []

    def read(self, *args, **kwargs):
        if self.name == name and len(refused) < 3:
            refused.append(name)
            raise PermissionError(13, "Access is denied")
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read)
    assert READS[name](home) and len(refused) == 3


def test_a_file_that_stays_locked_is_still_an_error(home, monkeypatch):
    monkeypatch.setattr(appdir, "PATIENCE", 0.1)

    def never(*_):
        raise PermissionError(13, "Access is denied")

    monkeypatch.setattr(os, "replace", never)
    with pytest.raises(PermissionError):
        Local(home / "data").write("ava", "homework", {"marks": {}})
    assert Local(home / "data").get("ava", "homework", "marks") == {"a": 1}
