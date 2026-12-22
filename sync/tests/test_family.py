"""Invented events, shaped like the Google Calendar API's."""
from datetime import date

from sources import family


def test_keeps_only_date_time_and_title():
    items = [{"summary": "Dentist", "start": {"dateTime": "2026-12-16T15:30:00-06:00"}, "end": {"dateTime": "2026-12-16T16:30:00-06:00"},
              "description": "private notes", "location": "123 Main", "attendees": [{"email": "a@example.com"}]},
             {"summary": "Trip", "start": {"date": "2026-12-26"}, "end": {"date": "2026-12-30"}},
             {"start": {"date": "2026-12-20"}, "end": {"date": "2026-12-21"}},
             {"summary": "Gone", "status": "cancelled", "start": {"date": "2026-12-20"}, "end": {"date": "2026-12-21"}}]
    assert family.events(items) == [
        {"date": "2026-12-16", "end": None, "time": "3:30 PM", "title": "Dentist"},
        {"date": "2026-12-20", "end": None, "time": None, "title": "Busy"},
        {"date": "2026-12-26", "end": "2026-12-29", "time": None, "title": "Trip"}]


def test_finds_the_calendar_by_name():
    cals = [{"id": "me@x", "summary": "Me", "primary": True}, {"id": "fam@group", "summary": "Family Calendar"}]
    assert family.pick(cals, "family") == "fam@group"
    assert family.pick(cals, "soccer") is None


def test_an_exact_name_wins_over_a_partial_one():
    cals = [{"id": "empty", "summary": "Family"}, {"id": "real", "summary": "Family Calendar"}]
    assert family.pick(cals, "Family Calendar") == "real"
    assert family.pick(cals, "family") == "empty"
