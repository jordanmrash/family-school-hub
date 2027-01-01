"""Readers for the three PowerSchool report emails. No AI involved.

Anything unexpected raises FormatChanged, so a changed report shows up as a
sync error instead of quietly losing grades.
"""

import re

from parsers import FormatChanged, iso_date  # noqa: F401

_ASSIGNMENT = re.compile(
    r"^\s*(\d\d/\d\d/\d{4})\s+(.+)\s+Grade:\s*(\S+)\s+"
    r"\((-|[\d.]+)/([\d.]+)(?:\s*=\s*[\d.]+%)?\)([\^*]*)\s*$"
)
_DATED = re.compile(r"^\s*\d\d/\d\d/\d{4}\s")
_COURSE = re.compile(
    r"^PERIOD (.+?): (.+) \(Teachers: (.+)\)\s*\n"
    r"\s*Current Grade:[ \t]*(\S+)??[ \t]*Absences:\s*(\d+)\s+Tardies:\s*(\d+)",
    re.M,
)


def _field(name: str, text: str) -> str:
    match = re.search(rf"^\s*{name}\s*:[ \t]*(\S.*?)\s*$", text, re.M)
    if not match:
        raise FormatChanged(f"progress report has no {name!r} line")
    return match[1]


def _status(mark: str, points, flags: str) -> str:
    if "^" in flags:
        return "exempt"
    if mark == "MISS":
        return "missing"
    if mark == "ABS":
        return "absent"
    return "ungraded" if points is None else "graded"


def _assignment(line: str) -> dict:
    match = _ASSIGNMENT.match(line)
    if not match:
        raise FormatChanged("progress report has an assignment line in an unknown layout")
    date, title, mark, points, possible, flags = match.groups()
    points = None if points == "-" else float(points)
    return {
        "date": iso_date(date),
        "title": re.sub(r"\s+", " ", title).strip(),
        "mark": None if mark == "*" else mark,
        "points": points,
        "possible": float(possible),
        "exempt": "^" in flags,
        "status": _status(mark, points, flags),
    }


def parse_progress(text: str) -> dict:
    grade = re.search(r"^\s*Current overall grade\*\*\s*:[ \t]*(\S+)", text, re.M)
    return {
        "term": _field("Grading period", text),
        "student": _field("Student", text),
        "course": _field("Course", text),
        "period": _field("Period", text),
        "teacher": _field("Instructor", text),
        "grade": grade[1] if grade else None,
        "assignments": [_assignment(l) for l in text.splitlines() if _DATED.match(l)],
    }


def parse_summary(text: str) -> dict:
    as_of = re.search(r"as of (\d\d/\d\d/\d{4})", text)
    courses = [
        {"period": p, "course": c, "teacher": t, "grade": g, "absences": int(a), "tardies": int(d)}
        for p, c, t, g, a, d in _COURSE.findall(text.replace("\r", ""))
    ]
    for course in courses:
        course["grade"] = course["grade"] or None
    if not as_of or not courses or len(courses) != len(re.findall(r"^PERIOD ", text, re.M)):
        raise FormatChanged("summary report has a course in an unknown layout")
    return {"as_of": iso_date(as_of[1]), "courses": courses}


def parse_attendance(text: str) -> dict:
    entries = [
        {"period": p, "date": iso_date(d), "code": c}
        for p, d, c in re.findall(r"(\w+\(\w\)) - (\d\d/\d\d/\d{4}) (\w+)", text)
    ]
    absences = re.search(r"(\d+) Absences", text)
    tardies = re.search(r"(\d+) Tardies", text)
    if not absences or not tardies or len(entries) != len(re.findall(r"\d\d/\d\d/\d{4}", text)):
        raise FormatChanged("attendance report is in an unknown layout")
    return {"entries": entries, "absences": int(absences[1]), "tardies": int(tardies[1])}
