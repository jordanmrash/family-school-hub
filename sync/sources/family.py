"""The family's shared Google calendar, read-only. Parents only: stored under parents/.

Only the date, time and title of each event are kept: no descriptions, places or guests.
"""
import json
from datetime import date, datetime, time, timedelta

import keychain
from runstate import CHICAGO

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]
DAYS = 28


def _clock(moment: datetime) -> str:
    return f"{(moment.hour - 1) % 12 + 1}:{moment.minute:02d} {'AM' if moment.hour < 12 else 'PM'}"


def events(items: list[dict]) -> list[dict]:
    out = []
    for item in items:
        if item.get("status") == "cancelled":
            continue
        title = (item.get("summary") or "Busy").strip()[:150]
        start, end = item["start"], item.get("end", {})
        if "dateTime" in start:
            moment = datetime.fromisoformat(start["dateTime"]).astimezone(CHICAGO)
            stop = datetime.fromisoformat(end["dateTime"]).astimezone(CHICAGO).date() if "dateTime" in end else moment.date()
            out.append({"date": moment.date().isoformat(), "end": stop.isoformat() if stop > moment.date() else None, "time": _clock(moment), "title": title})
        else:
            first = date.fromisoformat(start["date"])
            last = date.fromisoformat(end["date"]) - timedelta(days=1) if "date" in end else first
            out.append({"date": first.isoformat(), "end": last.isoformat() if last > first else None, "time": None, "title": title})
    return sorted(out, key=lambda e: (e["date"], e["time"] is not None, e["time"] or ""))


def pick(calendars: list[dict], name: str) -> str | None:
    exact = [c["id"] for c in calendars if c.get("summary", "").strip().lower() == name.lower()]
    return exact[0] if exact else next((c["id"] for c in calendars if name.lower() in c.get("summary", "").lower()), None)


def service():
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    creds = Credentials.from_authorized_user_info(json.loads(keychain.load("calendar-token")), SCOPES)
    if not creds.valid:
        creds.refresh(Request())
    return build("calendar", "v3", credentials=creds, cache_discovery=False)


def read(name: str, today: date) -> list[dict]:
    api = service()
    calendar = pick(api.calendarList().list().execute().get("items", []), name)
    if not calendar:
        raise keychain.SecretUnavailable(f"No calendar named like “{name}” is shared with this account")
    start = datetime.combine(today, time(), CHICAGO)
    found = api.events().list(calendarId=calendar, timeMin=start.isoformat(), timeMax=(start + timedelta(days=DAYS)).isoformat(),
                              singleEvents=True, orderBy="startTime", maxResults=250,
                              fields="items(status,summary,start,end)").execute()
    return events(found.get("items", []))
