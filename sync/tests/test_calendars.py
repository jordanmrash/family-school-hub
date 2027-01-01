"""Invented calendar feeds."""

from datetime import date

import pytest

from sources import calendars

ICS = "\r\n".join(
    [
        "BEGIN:VCALENDAR",
        "BEGIN:VEVENT",
        "UID:a",
        "SUMMARY:Winter Break - Schools Closed",
        "DTSTART;VALUE=DATE:20261221",
        "DTEND;VALUE=DATE:20270104",
        "END:VEVENT",
        "BEGIN:VEVENT",
        "UID:b",
        "SUMMARY:Chess Club Meeting",
        "DTSTART;TZID=America/Chicago:20261216T153000",
        "DTEND;TZID=America/Chicago:20261216T163000",
        "END:VEVENT",
        "BEGIN:VEVENT",
        "UID:c",
        "SUMMARY:Band Concert\\, Gym",
        " Folded",
        "DTSTART:20261217T010000Z",
        "END:VEVENT",
        "BEGIN:VEVENT",
        "UID:d",
        "SUMMARY:Long ago",
        "DTSTART;VALUE=DATE:20250101",
        "END:VEVENT",
        "BEGIN:VEVENT",
        "UID:e",
        "SUMMARY:Far away",
        "DTSTART;VALUE=DATE:20270601",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
)
TODAY = date(2026, 12, 15)


def test_ics_events_in_the_next_four_weeks():
    got = calendars.parse_ics(ICS, TODAY, "Brooks")
    assert [(e["date"], e["end"], e["time"], e["title"], e["kind"]) for e in got] == [
        ("2026-12-16", None, "3:30 PM", "Chess Club Meeting", "activity"),
        ("2026-12-16", None, "7:00 PM", "Band Concert, GymFolded", "event"),
        ("2026-12-21", "2027-01-03", None, "Winter Break - Schools Closed", "closed"),
    ]
    assert all(e["source"] == "Brooks" for e in got)


RSS = """<?xml version="1.0"?><rss><channel>
<item><title>Wed 12-16 -All Day- Late Arrival for Students - 9:12 am</title></item>
<item><title>Thu 12-17 6:30pm Board Meeting</title></item>
<item><title>Tue 12-22 - Thu 12-31 -All Day- Winter Break - No School for Students</title></item>
<item><title>Mon 1-4 -All Day- Classes Resume</title></item>
<item><title>Mon 3-1 -All Day- Too far</title></item>
</channel></rss>"""


def test_tandem_key_dates_cross_the_new_year():
    got = calendars.parse_tandem(RSS, TODAY, "OPRFHS")
    assert [(e["date"], e["end"], e["time"], e["kind"]) for e in got] == [
        ("2026-12-16", None, None, "schedule"),
        ("2026-12-17", None, "6:30 PM", "event"),
        ("2026-12-22", "2026-12-31", None, "closed"),
        ("2027-01-04", None, None, "schedule"),
    ]


@pytest.mark.parametrize("bad", ["<html>blocked</html>", "BEGIN:VCALENDAR\nEND:VCALENDAR"])
def test_a_feed_that_is_not_a_calendar_is_an_error(bad):
    with pytest.raises(calendars.FeedError):
        calendars.parse_ics(bad, TODAY, "X") if "html" not in bad else calendars.parse_tandem(bad, TODAY, "X")


def test_repeating_meetings_are_activities_and_hidden_on_days_off(monkeypatch):
    lines = ["BEGIN:VCALENDAR"]
    for n, day in enumerate(("20261216", "20261218", "20261223", "20261230")):
        lines += [
            "BEGIN:VEVENT",
            f"UID:{n}",
            "SUMMARY:Rainbow Revolution",
            f"DTSTART;TZID=America/Chicago:{day}T153000",
            "END:VEVENT",
        ]
    lines += [
        "BEGIN:VEVENT",
        "UID:x",
        "SUMMARY:Holiday Tea",
        "DTSTART;VALUE=DATE:20261216",
        "END:VEVENT",
        "BEGIN:VEVENT",
        "UID:y",
        "SUMMARY:Winter Break - Schools Closed",
        "DTSTART;VALUE=DATE:20261221",
        "DTEND;VALUE=DATE:20270104",
        "END:VEVENT",
        "END:VCALENDAR",
    ]
    monkeypatch.setattr(calendars, "fetch", lambda url: "\r\n".join(lines))
    got = calendars.read([{"name": "Brooks", "type": "ics", "url": "u"}], TODAY)
    assert [(e["date"], e["title"], e["kind"]) for e in got] == [
        ("2026-12-16", "Holiday Tea", "event"),
        ("2026-12-16", "Rainbow Revolution", "activity"),
        ("2026-12-18", "Rainbow Revolution", "activity"),
        ("2026-12-21", "Winter Break - Schools Closed", "closed"),
    ]
