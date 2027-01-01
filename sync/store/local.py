"""The family's data, saved as files on this computer. Nothing is sent anywhere."""

import json
import re
from pathlib import Path

import appdir
from appdir import HOME

_PART = re.compile(r"[a-z][a-z0-9_-]*")


class Local:
    def __init__(self, folder: Path = HOME / "data"):
        self.folder = Path(folder)

    def _file(self, owner: str, name: str) -> Path:
        if not _PART.fullmatch(owner) or not _PART.fullmatch(name):
            raise ValueError("bad data name")
        return self.folder / owner / f"{name}.json"

    def collection(self, owner: str, name: str) -> dict:
        path = self._file(owner, name)
        return json.loads(appdir.read(path)) if path.exists() else {}

    def get(self, owner: str, name: str, key: str):
        return self.collection(owner, name).get(key)

    def write(self, owner: str, name: str, docs: dict) -> None:
        path = self._file(owner, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        appdir.save(path, json.dumps(self.collection(owner, name) | docs))
