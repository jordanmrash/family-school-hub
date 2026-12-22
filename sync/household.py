"""One family's settings: who the parents and kids are, and which schools they attend.

Kept outside the program's folder, so the app itself holds nothing about any family.
"""
import json
import os
import re
from pathlib import Path
from urllib.parse import urlsplit

from runstate import STATE_DIR
from schools import SCHOOLS, SYSTEMS

PATH = Path(os.environ.get("FAMILY_HUB_SETTINGS") or STATE_DIR / "family.json")
RULES = Path(__file__).resolve().parent.parent / "firestore.rules.template"
RESERVED = {"parents", "internal", "both", "shared", "new"}
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+")
_ID = re.compile(r"[a-z][a-z0-9-]{0,30}")


class SetupError(ValueError):
    """The settings are missing or wrong. Messages name the setting, never its value."""


def _text(item: dict, field: str, whose: str) -> str:
    value = item.get(field)
    if not isinstance(value, str) or not value.strip():
        raise SetupError(f"{whose} needs a {field}")
    return value.strip()


def _email(value) -> str:
    if not isinstance(value, str) or not _EMAIL.fullmatch(value):
        raise SetupError("an email address in the settings is not valid")
    return value.lower()


def _student(kid: dict) -> tuple[str, dict]:
    key = kid.get("id")
    if not isinstance(key, str) or not _ID.fullmatch(key) or key in RESERVED:
        raise SetupError("each kid needs a short id made of lowercase letters")
    school = SCHOOLS.get(kid.get("school"))
    if not school:
        raise SetupError(f"{key}'s school is not one this app supports")
    system = SYSTEMS[school["system"]]
    return key, {
        "name": _text(kid, "name", key), "alsoCalled": list(kid.get("alsoCalled", [])), "grade": int(kid["grade"]) if "grade" in kid else None,
        "portalName": _text(kid, "portalName", key), "school": school["name"], "described": school["described"], "system": school["system"],
        "calendars": school["calendars"], **{k: system[k] for k in ("portal", "source", "upcoming")}}


def _local(url: str) -> str:
    parts = urlsplit(url)
    if parts.scheme != "http" or parts.username or parts.hostname not in ("127.0.0.1", "localhost"):
        raise SetupError("the AI model must run on this computer, so email never leaves it")
    return url.rstrip("/")


def build(raw: dict) -> tuple[dict, dict]:
    """Settings → (students by id, options). Anything wrong raises SetupError."""
    parents = [{"name": _text(p, "name", "a parent"), "email": _email(p.get("email"))} for p in raw.get("parents", [])]
    kids = [_student(k) for k in raw.get("students", [])]
    if not parents or not kids:
        raise SetupError("the settings need at least one parent and one kid")
    students = dict(kids)
    names = [(p["system"], p["portalName"].lower()) for _, p in kids]
    if len(students) < len(kids) or len(set(names)) < len(names):
        raise SetupError("two kids have the same id or the same name at school")
    ai = raw.get("summaries")
    return students, {
        "parents": parents, "run_at": raw.get("runAt", ["08:00", "18:00"]), "email_days": 7, "first_run_days": 30,
        "model": _text(ai, "model", "summaries") if ai else None, "model_url": _local(ai.get("url", "http://127.0.0.1:8000/v1")) if ai else None,
        "classroom_forwarders": [_email(e) for e in raw.get("forwarders", [])], "family_calendar": raw.get("familyCalendar"),
        "website": raw.get("website")}


def load(path: Path = PATH) -> tuple[dict, dict]:
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise SetupError("Family School Hub is not set up on this computer yet") from None
    except ValueError:
        raise SetupError("the family settings file is damaged") from None
    return build(raw)


def sources(students: dict, config: dict) -> list[str]:
    """What this family's update reads, in order."""
    wanted = {"skyward": any(p["portal"] == "skyward" for p in students.values()), "summaries": bool(config["model"]), "family": bool(config["family_calendar"])}
    return [s for s in ("gmail", "skyward", "summaries", "calendar", "family") if wanted.get(s, True)]


def rules(config: dict) -> str:
    """The database access rules for this family's parents."""
    return RULES.read_text(encoding="utf-8").replace("__PARENTS__", ", ".join(f"'{_email(p['email'])}'" for p in config["parents"]))
