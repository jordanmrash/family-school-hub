"""Where this app keeps its things. One place, so nothing can overlap with another program."""
import os
import sys
from pathlib import Path

WINDOWS = sys.platform == "win32"
_TEST_HOME = os.environ.get("FAMILY_HUB_HOME")
NAME = "FamilySchoolHubApp"
BASE = Path(os.environ.get("LOCALAPPDATA", Path.home())) if WINDOWS else Path.home() / "Library" / "Application Support"
HOME = Path(_TEST_HOME) if _TEST_HOME else BASE / NAME
SECRETS = "family-school-hub-app" + ("-test" if _TEST_HOME else "")
LABEL = "com.familyschoolhub.app"
VERSION = "0.6.0"
TESTING = bool(_TEST_HOME)  # a try-out copy never changes what starts at sign-in
PACKAGED = hasattr(sys, "_MEIPASS")  # the desktop app, not the zip version or the source
ROOT = Path(sys._MEIPASS) if PACKAGED else Path(__file__).resolve().parent.parent
PORT = int(os.environ.get("FAMILY_HUB_PORT", 47800)) if TESTING else 47800


def program(option: str) -> list[str]:
    """How to start --serve or --update. The desktop app is one program, so it runs itself with that option."""
    if PACKAGED:
        return [sys.executable, option]
    folder = Path(__file__).resolve().parent
    return [sys.executable, str(folder / "main.py")] if option == "--update" else [sys.executable, str(folder / "app.py"), option]


def prepare() -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    if not WINDOWS:  # Windows already limits this folder to the signed-in user
        HOME.chmod(0o700)
