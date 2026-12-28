"""One family's settings: who the parents and kids are, and which schools they attend.

Kept outside the program's folder, so the app itself holds nothing about any family.
"""
import json
import os
import re
from pathlib import Path

from runstate import STATE_DIR
from schools import SCHOOLS, SYSTEMS

SKYWARD_NOT_CONNECTED = "Skyward isn’t connected yet. Add it in Settings."
PATH = STATE_DIR / "family.json"
RESERVED = {"parents", "internal", "both", "shared", "new"}
_EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(\.[A-Za-z0-9-]+)+")
_WORDS = {"firstName": "first name", "lastName": "last name"}


class SetupError(ValueError):
    """The settings are missing or wrong. Messages name the setting, never its value."""


def _text(item: dict, field: str, whose: str) -> str:
    value = item.get(field)
    if not isinstance(value, str) or not value.strip():
        raise SetupError(f"Enter a {_WORDS[field]} for {whose}")
    return value.strip()


def _email(value) -> str:
    if not isinstance(value, str) or not _EMAIL.fullmatch(value):
        raise SetupError("That email address doesn’t look right")
    return value.lower()


def _slug(name: str, taken: set) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:20]
    base = base if re.match(r"[a-z]", base) and base not in RESERVED else f"kid-{base}".strip("-")
    return next(i for i in (base, *(f"{base}-{n}" for n in range(2, 99))) if i not in taken)


def _student(kid: dict, taken: set) -> tuple[str, dict]:
    first = _text(kid, "firstName", "each kid")
    last = _text(kid, "lastName", first)
    name = str(kid.get("nickname") or "").strip() or first
    school = SCHOOLS.get(kid.get("school"))
    if not school:
        raise SetupError(f"Choose a school for {name}")
    grade = kid.get("grade")
    if not isinstance(grade, int) or not 0 <= grade <= 12:
        raise SetupError(f"Choose a grade for {name}")
    system = SYSTEMS[school["system"]]
    return _slug(name, taken), {
        "name": name, "alsoCalled": [first] if first.lower() != name.lower() else [], "grade": grade,
        # Skyward shows the full first name; PowerSchool's emails say "First L."
        "portalName": first if system["portal"] == "skyward" else f"{first} {last[0]}.",
        "school": school["name"], "described": school["described"], "system": school["system"],
        "canvas": kid.get("canvas") is True and system["upcoming"] == "canvas",
        "calendars": school["calendars"], **{k: system[k] for k in ("portal", "source", "upcoming")}}


# How often to update, in Chicago time. Never more often than this: each update signs in to the school's site.
UPDATES = {"manual": [], "daily": ["18:00"], "twice": ["08:00", "18:00"], "often": ["06:00", "10:00", "14:00", "18:00", "22:00"]}


def build(raw: dict) -> tuple[dict, dict]:
    """Settings → (students by id, options). Anything wrong raises SetupError, in words a parent can act on."""
    parents = [{"name": p.strip()} for p in raw.get("parents", []) if isinstance(p, str) and p.strip()]
    if not parents or not raw.get("students"):
        raise SetupError("Add at least one parent and one kid")
    students: dict = {}
    for kid in raw["students"]:
        key, profile = _student(kid, set(students))
        students[key] = profile
    names = [(p["system"], p["portalName"].lower()) for p in students.values()]
    if len(set(names)) < len(names):
        raise SetupError("Two kids at the same school have the same name, so their reports can’t be told apart")
    summarizer = raw.get("summarizer", "gemini")
    if summarizer not in ("gemini", "own", "builtin"):
        raise SetupError("Choose which AI writes the summaries")
    updates = raw.get("updates", "twice")
    if not isinstance(updates, str) or updates not in UPDATES:
        raise SetupError("Choose how often to update")
    return students, {
        "summarizer": summarizer, "parents": parents, "gmail": _email(raw.get("gmail")), "run_at": UPDATES[updates], "email_days": 7, "first_run_days": 30,
        "summaries": raw.get("summaries") is True, "family_calendar": raw.get("familyCalendar") is True,
        "classroom_forwarders": [_email(e) for e in raw.get("forwarders", [])]}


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
    wanted = {"skyward": any(p["portal"] == "skyward" for p in students.values()), "canvas": any(p["canvas"] for p in students.values()), "summaries": config["summaries"], "family": config["family_calendar"]}
    return [s for s in ("gmail", "skyward", "canvas", "summaries", "calendar", "family") if wanted.get(s, True)]


def save(raw: dict, path: Path = PATH) -> tuple[dict, dict]:
    built = build(raw)
    path.parent.mkdir(parents=True, exist_ok=True)
    new = path.with_suffix(".new")
    new.write_text(json.dumps(raw, indent=2), encoding="utf-8")
    os.replace(new, path)
    return built
