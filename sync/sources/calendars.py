"""Public school calendars: iCalendar feeds (D97) and Tandem key-dates RSS (OPRFHS).

Only the next four weeks are kept. Recurring-event rules are not expanded: these feeds list each date separately.
"""

import re
import urllib.request
import xml.etree.ElementTree as ElementTree
from collections import Counter
from datetime import UTC, date, datetime, timedelta

from runstate import CHICAGO

WEEKS = 4
AGENT = "Mozilla/5.0 (Macintosh) family-school-hub"
_CLOSED = re.compile(r"closed|no school|\bbreak\b|no classes|non-attendance|day off", re.I)
_SCHEDULE = re.compile(r"late arrival|late start|early dismissal|half[- ]day|resume|e-learning|finals?\b|exam", re.I)
_ACTIVITY = re.compile(
    r"\bclub\b|practice|rehearsal|intramural|mentoring|student council|yearbook|best buddies|\bcrew\b", re.I
)


class FeedError(ValueError):
    pass


def fetch(url: str) -> str:
    request = urllib.request.Request(url, headers={"User-Agent": AGENT})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read().decode("utf-8", "replace")


def _kind(title: str) -> str:
    return (
        "closed"
        if _CLOSED.search(title)
        else "schedule"
        if _SCHEDULE.search(title)
        else "activity"
        if _ACTIVITY.search(title)
        else "event"
    )


def _clock(hour: int, minute: int) -> str:
    return f"{(hour - 1) % 12 + 1}:{minute:02d} {'AM' if hour < 12 else 'PM'}"


def _event(day: date, end: date | None, clock: tuple | None, title: str, source: str) -> dict:
    return {
        "date": day.isoformat(),
        "end": end.isoformat() if end and end > day else None,
        "time": _clock(*clock) if clock else None,
        "title": title[:200],
        "kind": _kind(title),
        "source": source,
        "_sort": (day, clock or (-1, 0)),
    }


def _window(events: list, today: date) -> list:
    last = today + timedelta(weeks=WEEKS)
    kept = [e for e in events if e["date"] <= last.isoformat() and (e["end"] or e["date"]) >= today.isoformat()]
    return [{k: v for k, v in e.items() if k != "_sort"} for e in sorted(kept, key=lambda e: e["_sort"])]


def _when(name: str, value: str):
    if "VALUE=DATE" in name or re.fullmatch(r"\d{8}", value):
        return datetime.strptime(value[:8], "%Y%m%d").date(), None
    moment = datetime.strptime(value[:15], "%Y%m%dT%H%M%S")
    moment = moment.replace(tzinfo=UTC).astimezone(CHICAGO) if value.endswith("Z") else moment
    return moment.date(), (moment.hour, moment.minute)


def parse_ics(text: str, today: date, source: str) -> list[dict]:
    if "BEGIN:VCALENDAR" not in text or "BEGIN:VEVENT" not in text:
        raise FeedError(f"{source} calendar feed is empty or not a calendar")
    lines = re.sub(r"\r?\n[ \t]", "", text).splitlines()
    events, current = [], None
    for line in lines:
        if line == "BEGIN:VEVENT":
            current = {}
        elif line == "END:VEVENT" and current is not None:
            if "DTSTART" in current and current.get("SUMMARY"):
                day, clock = _when(*current["DTSTART"])
                end = None
                if "DTEND" in current:
                    end, end_clock = _when(*current["DTEND"])
                    end = end - timedelta(days=1) if end_clock is None else end
                events.append(_event(day, end, clock, current["SUMMARY"][1], source))
            current = None
        elif current is not None and ":" in line:
            name, value = line.split(":", 1)
            key = name.split(";")[0]
            if key == "SUMMARY":
                value = re.sub(r"\\([,;\\])", r"\1", value).replace("\\n", " ").replace("\\N", " ").strip()
            current[key] = (name, value)
    return _window(events, today)


_KEY_DATE = re.compile(
    r"\w{3} (\d{1,2})-(\d{1,2})(?: - \w{3} (\d{1,2})-(\d{1,2}))? (-All Day-|\d{1,2}(?::\d{2})?[ap]m) (.+)"
)


def _dated(month: str, number: str, today: date) -> date:
    year = today.year + (int(month) < today.month - 6) - (int(month) > today.month + 6)
    return date(year, int(month), int(number))


def parse_tandem(xml: str, today: date, source: str) -> list[dict]:
    try:
        root = ElementTree.fromstring(xml)
        if root.tag != "rss":
            raise ElementTree.ParseError("not rss")
        titles = [(i.findtext("title") or "").strip() for i in root.iter("item")]
    except ElementTree.ParseError:
        raise FeedError(f"{source} calendar feed is not readable") from None
    events = []
    for title in titles:
        found = _KEY_DATE.fullmatch(title)
        if not found:
            continue
        month, number, end_month, end_number, when, name = found.groups()
        clock = None
        if when != "-All Day-":
            time = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?([ap])m", when)
            clock = (int(time[1]) % 12 + (12 if time[3] == "p" else 0), int(time[2] or 0))
        start = _dated(month, number, today)
        events.append(
            _event(start, _dated(end_month, end_number, today) if end_month else None, clock, name.strip(), source)
        )
    if titles and not events:
        raise FeedError(f"{source} calendar layout was not recognized")
    return _window(events, today)


def read(feeds: list[dict], today: date) -> list[dict]:
    out = []
    for feed in feeds:
        text = fetch(feed["url"])
        out += (parse_tandem if feed["type"] == "tandem" else parse_ics)(text, today, feed["name"])
    repeats = Counter(e["title"].lower() for e in out if e["time"])
    off = [(e["date"], e["end"] or e["date"]) for e in out if e["kind"] == "closed"]
    kept, seen = [], set()  # the district and school feeds repeat closures
    for e in sorted(out, key=lambda e: (e["date"], e["time"] or "", e["title"])):
        if e["kind"] == "event" and repeats[e["title"].lower()] >= 3:
            e["kind"] = "activity"  # a weekly club or practice
        key = (e["date"], e["title"].lower())
        if key in seen or (e["kind"] == "activity" and any(a <= e["date"] <= b for a, b in off)):
            continue
        seen.add(key)
        kept.append(e)
    return kept
