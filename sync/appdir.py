"""Where this app keeps its things. One place, so nothing can overlap with another program."""

import os
import sys
from pathlib import Path
from time import monotonic, sleep

WINDOWS = sys.platform == "win32"
_TEST_HOME = os.environ.get("FAMILY_HUB_HOME")
NAME = "FamilySchoolHubApp"
BASE = Path(os.environ.get("LOCALAPPDATA", Path.home())) if WINDOWS else Path.home() / "Library" / "Application Support"
HOME = Path(_TEST_HOME) if _TEST_HOME else BASE / NAME
SECRETS = "family-school-hub-app" + ("-test" if _TEST_HOME else "")
LABEL = "com.familyschoolhub.app"
VERSION = "0.7.0"
TESTING = bool(_TEST_HOME)  # a try-out copy never changes what starts at sign-in
PACKAGED = hasattr(sys, "_MEIPASS")  # the desktop app, not the zip version or the source
ROOT = Path(sys._MEIPASS) if PACKAGED else Path(__file__).resolve().parent.parent
PORT = int(os.environ.get("FAMILY_HUB_PORT", 47800)) if TESTING else 47800

PATIENCE = 3  # seconds to wait for a file that's in use


def _when_free(work):
    """Windows refuses to replace a file while another part of the app, or a virus scanner, has it open. That's over in a moment."""
    end = monotonic() + PATIENCE
    while True:
        try:
            return work()
        except PermissionError:
            if monotonic() >= end:
                raise
            sleep(0.01)


def read(path: Path) -> str:
    return _when_free(lambda: path.read_text(encoding="utf-8"))


def save(path: Path, text: str) -> None:
    """Saves the whole file or nothing: a crash midway never leaves half of one."""
    new = path.with_suffix(".new")
    new.write_text(text, encoding="utf-8")
    _when_free(lambda: os.replace(new, path))


def program(option: str) -> list[str]:
    """How to start --serve or --update. The desktop app is one program, so it runs itself with that option."""
    if PACKAGED:
        return [sys.executable, option]
    folder = Path(__file__).resolve().parent
    return (
        [sys.executable, str(folder / "main.py")]
        if option == "--update"
        else [sys.executable, str(folder / "app.py"), option]
    )


def prepare() -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    if not WINDOWS:  # Windows already limits this folder to the signed-in user
        HOME.chmod(0o700)
