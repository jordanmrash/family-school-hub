"""Invented events, in the form Google Calendar's private address sends."""

from datetime import date

import pytest

from sources import family

ICS = """BEGIN:VCALENDAR
VERSION:2.0
PRODID:x
BEGIN:VEVENT
UID:1
DTSTART:20261216T213000Z
DTEND:20261216T223000Z
SUMMARY:Dentist
DESCRIPTION:private notes
LOCATION:123 Main
END:VEVENT
BEGIN:VEVENT
UID:2
DTSTART;VALUE=DATE:20261226
DTEND;VALUE=DATE:20261230
SUMMARY:Trip
END:VEVENT
BEGIN:VEVENT
UID:3
DTSTART;TZID=America/Chicago:20260901T180000
DTEND;TZID=America/Chicago:20260901T190000
RRULE:FREQ=WEEKLY;BYDAY=TU
EXDATE;TZID=America/Chicago:20261222T180000
SUMMARY:Piano
END:VEVENT
BEGIN:VEVENT
UID:4
STATUS:CANCELLED
DTSTART;VALUE=DATE:20261220
DTEND;VALUE=DATE:20261221
SUMMARY:Gone
END:VEVENT
END:VCALENDAR
""".replace("\n", "\r\n")


def test_keeps_only_date_time_and_title_and_repeats_weekly_plans():
    assert family.events(ICS, date(2026, 12, 14)) == [
        {"date": "2026-12-15", "end": None, "time": "6:00 PM", "title": "Piano"},
        {"date": "2026-12-16", "end": None, "time": "3:30 PM", "title": "Dentist"},
        {"date": "2026-12-26", "end": "2026-12-29", "time": None, "title": "Trip"},
        {"date": "2026-12-29", "end": None, "time": "6:00 PM", "title": "Piano"},
        {"date": "2027-01-05", "end": None, "time": "6:00 PM", "title": "Piano"},
    ]


def test_only_google_calendar_addresses_are_opened():
    good = "https://calendar.google.com/calendar/ical/a%40example.com/private-0a1b/basic.ics"
    assert family.check(f" {good} ") == good
    for bad in (
        "http://localhost/x",
        "file:///etc/passwd",
        good + "?x",
        "https://calendar.google.com.evil.example/calendar/ical/a/private-0/basic.ics",
        "https://calendar.google.com/calendar/u/0/r",
    ):
        with pytest.raises(family.CalendarError):
            family.check(bad)
