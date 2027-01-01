"""The family's Google Calendar, read through its private iCal address. Read-only.

Only the date, time and title of each event are kept: no descriptions, places or guests.
"""

import re
import urllib.request
from datetime import date, datetime, timedelta

import icalendar
import recurring_ical_events

import keychain
from runstate import CHICAGO

DAYS = 28
_ADDRESS = re.compile(r"https://calendar\.google\.com/calendar/ical/[^/\s]+/(private-[0-9a-z]+|public)/basic\.ics")


class CalendarError(RuntimeError):
    pass


def check(address: str) -> str:
    address = address.strip()
    if not _ADDRESS.fullmatch(address):
        raise CalendarError(
            "That isn’t a Google Calendar iCal address. It starts with https://calendar.google.com/calendar/ical/ and ends with basic.ics"
        )
    return address


def _clock(moment: datetime) -> str:
    return f"{(moment.hour - 1) % 12 + 1}:{moment.minute:02d} {'AM' if moment.hour < 12 else 'PM'}"


def events(text: str, today: date) -> list[dict]:
    try:
        calendar = icalendar.Calendar.from_ical(text)
    except ValueError:
        raise CalendarError("Google Calendar sent something that isn’t a calendar") from None
    out = []
    for item in recurring_ical_events.of(calendar).between(today, today + timedelta(days=DAYS)):
        if str(item.get("STATUS", "")).upper() == "CANCELLED":
            continue
        start, end = item.start, item.end
        timed = isinstance(start, datetime)
        if timed:
            start, end = (m.astimezone(CHICAGO) if m.tzinfo else m.replace(tzinfo=CHICAGO) for m in (start, end))
        first = start.date() if timed else start
        last = (end - timedelta(seconds=1)).date() if timed else end - timedelta(days=1)
        out.append(
            {
                "date": first.isoformat(),
                "end": last.isoformat() if last > first else None,
                "time": _clock(start) if timed else None,
                "title": str(item.get("SUMMARY") or "Busy").strip()[:150],
                "_at": start.timestamp() if timed else 0,
            }
        )
    out.sort(key=lambda e: (e["date"], e["_at"]))
    return [{k: v for k, v in e.items() if k != "_at"} for e in out]


def fetch(address: str) -> str:
    try:
        with urllib.request.urlopen(check(address), timeout=60) as response:
            return response.read().decode("utf-8", "replace")
    except OSError:
        raise CalendarError(
            "Google Calendar could not be read. Check that the private address is still current"
        ) from None


def read(today: date) -> list[dict]:
    return events(fetch(keychain.load("calendar")), today)
