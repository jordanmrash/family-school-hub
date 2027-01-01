"""A kid's coming work, read from their private Canvas calendar link. Read-only.

Only the title, class and due date of each assignment are kept. The link says when work is
due, not whether it was turned in.
"""

import re
import urllib.request
from datetime import date, datetime, timedelta

import icalendar

import keychain
from runstate import CHICAGO

DAYS = 60
_ADDRESS = re.compile(r"https://op97\.instructure\.com/feeds/calendars/user_[A-Za-z0-9]+\.ics")
_NAMED = re.compile(r"(.+?)\s*\[([^\[\]]+)\]")  # "Lab report [Science 6]"


class CanvasError(RuntimeError):
    pass


def check(address: str) -> str:
    address = address.strip()
    if not _ADDRESS.fullmatch(address):
        raise CanvasError(
            "That isn’t a District 97 Canvas calendar link. It starts with https://op97.instructure.com/feeds/calendars/ and ends with .ics"
        )
    return address


def work(text: str, today: date) -> list[dict]:
    try:
        calendar = icalendar.Calendar.from_ical(text)
    except (ValueError, IndexError):
        raise CanvasError("Canvas sent something that isn’t a calendar") from None
    if calendar.name != "VCALENDAR":
        raise CanvasError("Canvas sent something that isn’t a calendar")
    out = []
    for item in calendar.walk("VEVENT"):
        if "calendar-event" in str(item.get("UID", "")) or not item.get("DTSTART"):
            continue  # a plan or class event, not something to turn in
        due = item["DTSTART"].dt
        if isinstance(due, datetime):
            due = (due.astimezone(CHICAGO) if due.tzinfo else due).date()
        if today <= due <= today + timedelta(days=DAYS):
            title = str(item.get("SUMMARY") or "Assignment").strip()
            named = _NAMED.fullmatch(title)
            out.append(
                {
                    "course": (named[2] if named else "Canvas")[:100],
                    "title": (named[1] if named else title)[:200],
                    "due": due.isoformat(),
                }
            )
    return sorted(out, key=lambda w: (w["due"], w["course"], w["title"]))


def fetch(address: str) -> str:
    try:
        with urllib.request.urlopen(check(address), timeout=60) as response:
            return response.read().decode("utf-8", "replace")
    except OSError:
        raise CanvasError("Canvas could not be read. Check that the calendar link still works") from None


def read(student: str, today: date) -> list[dict]:
    return work(fetch(keychain.load(f"canvas-{student}")), today)
