"""Reader for Skyward's daily attendance email (OPRFHS)."""

import re

from parsers import FormatChanged


def parse_attendance(text: str) -> dict:
    student = re.search(r"Today's Attendance Entries for (.+?):", text)
    entries = [
        {"period": p.lstrip("0") or "0", "note": note.strip()}
        for p, note in re.findall(r"^Period (\w+),[ \t]*(\S.*)$", text, re.M)
    ]
    if not student or not entries:
        raise FormatChanged("daily attendance email is in an unknown layout")
    return {"student": student[1], "entries": entries}
