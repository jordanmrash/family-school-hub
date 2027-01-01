"""All names here are invented."""

import pytest

from parsers import skyward_alerts as sky

DAILY = """Today's Attendance Entries for ALEX B DOE:\t\r
\t\r
Period 01,  Teacher Entered Tardy\t\r
Period 04,  Resource - EFSS\t\r
\t\r
This is a daily notification of all attendance notations.
"""


def test_entries():
    assert sky.parse_attendance(DAILY) == {
        "student": "ALEX B DOE",
        "entries": [{"period": "1", "note": "Teacher Entered Tardy"}, {"period": "4", "note": "Resource - EFSS"}],
    }


def test_no_entries_is_an_error():
    with pytest.raises(sky.FormatChanged):
        sky.parse_attendance("Today's Attendance Entries for ALEX B DOE:\n\nThis is a daily notification")
