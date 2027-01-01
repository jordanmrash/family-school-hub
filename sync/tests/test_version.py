"""Every file that states the version agrees, so nothing a visitor reads is out of date."""

import json
import re
import tomllib
from pathlib import Path

from appdir import VERSION

ROOT = Path(__file__).resolve().parents[2]


def _json(name: str) -> dict:
    return json.loads((ROOT / "frontend" / name).read_text(encoding="utf-8"))


def test_every_project_file_has_the_same_version():
    lock = _json("package-lock.json")
    python = tomllib.loads((ROOT / "sync" / "pyproject.toml").read_text(encoding="utf-8"))
    assert {
        python["project"]["version"],
        _json("package.json")["version"],
        lock["version"],
        lock["packages"][""]["version"],
    } == {VERSION}


def test_the_newest_version_listed_is_this_one():
    changes = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert re.findall(r"^## (\d\S+)", changes, re.M)[0] == VERSION


def test_the_readme_names_this_version():
    assert f"The newest version is **{VERSION}**" in (ROOT / "README.md").read_text(encoding="utf-8")
