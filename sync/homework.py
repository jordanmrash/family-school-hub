"""Homework marks and homework the family types in. Kept separate from school data."""
import secrets
import threading
from datetime import date, datetime

from household import SetupError
from runstate import CHICAGO

STATUSES = ("todo", "done", "turned_in", "closed")
_lock = threading.Lock()


def read(store, kid: str) -> dict:
    """What the family has marked or typed in for this kid."""
    return {
        "marks": store.get(kid, "homework", "marks") or {},
        "added": store.get(kid, "homework", "added") or {}
    }


def mark(store, kid: str, key: str, status: str, by: str) -> dict:
    """Mark a homework item as todo, done, turned_in, or closed."""
    if not isinstance(key, str) or not (1 <= len(key) <= 400):
        raise SetupError("Something went wrong. Please try again")
    if not isinstance(status, str) or status not in STATUSES:
        raise SetupError("Something went wrong. Please try again")

    with _lock:
        hw = read(store, kid)
        marks = hw["marks"].copy()
        added = hw["added"].copy()

        if status == "todo":
            marks.pop(key, None)
        else:
            marks[key] = {
                "status": status,
                "by": by,
                "at": datetime.now(CHICAGO).date().isoformat()
            }

        store.write(kid, "homework", {"marks": marks, "added": added})
        return read(store, kid)


def add(store, kid: str, title: str, course: str, due: str | None, by: str) -> dict:
    """Add homework the family typed in by hand."""
    if not isinstance(title, str) or not (1 <= len(title.strip()) <= 200):
        raise SetupError("Write what the homework is first")
    if not isinstance(course, str) or len(course) > 100:
        raise SetupError("Something went wrong. Please try again")
    if due is not None:
        if not isinstance(due, str):
            raise SetupError("Choose a real date, or leave it empty")
        try:
            if date.fromisoformat(due).isoformat() != due:
                raise SetupError("Choose a real date, or leave it empty")
        except ValueError:
            raise SetupError("Choose a real date, or leave it empty") from None

    with _lock:
        hw = read(store, kid)
        marks = hw["marks"].copy()
        added = hw["added"].copy()

        id = secrets.token_hex(6)
        added[id] = {
            "title": title.strip(),
            "course": course,
            "due": due,
            "by": by
        }

        store.write(kid, "homework", {"marks": marks, "added": added})
        return read(store, kid)


def remove(store, kid: str, id: str) -> dict:
    """Remove a homework item the family typed in."""
    if not isinstance(id, str):
        return read(store, kid)

    with _lock:
        hw = read(store, kid)
        marks = hw["marks"].copy()
        added = hw["added"].copy()

        added.pop(id, None)
        marks.pop(f"h:{id}", None)

        store.write(kid, "homework", {"marks": marks, "added": added})
        return read(store, kid)
