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


def prepare() -> None:
    HOME.mkdir(parents=True, exist_ok=True)
    if not WINDOWS:  # Windows already limits this folder to the signed-in user
        HOME.chmod(0o700)
