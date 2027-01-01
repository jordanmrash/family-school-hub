"""Google Classroom guardian summaries (daily or weekly), direct or forwarded.

The email's links are never kept: Google warns that anyone holding them may be able to
change the guardian's settings.
"""

import re
from datetime import date, datetime, timedelta

from bs4 import BeautifulSoup

from parsers import FormatChanged

TITLE = re.compile(r"(?:Daily|Weekly) summary for (.+)")
_DUE = re.compile(r"Due (?:([A-Z][a-z]{2}) (\d{1,2})(?:, (\d{4}))?|(Today|Tomorrow))(?:,? .*)?$", re.I)
_POSTED = re.compile(r"Posted on ([A-Z][a-z]{2} \d{1,2}, \d{4}),.* by .+")
_NEW = re.compile(r"New (assignment|material|announcement|question|quiz assignment)s?$", re.I)
_OPEN, _END = "View in Classroom", "Don't see a class?"


def _date(text: str) -> str | None:
    for style in ("%b %d, %Y", "%B %d, %Y"):
        try:
            return datetime.strptime(text, style).date().isoformat()
        except ValueError:
            pass
    return None


def _due(line: str, sent: date) -> str | None:
    found = _DUE.match(line)
    if not found:
        return None
    month, number, year, word = found.groups()
    if word:
        return (sent + timedelta(days=word.lower() == "tomorrow")).isoformat()
    due = _date(f"{month} {number}, {year or sent.year}")
    if due and not year and date.fromisoformat(due) < sent - timedelta(days=180):  # December email, January date
        due = _date(f"{month} {number}, {sent.year + 1}")
    return due


def _tidy(lines: list[str]) -> str:
    return "\n".join(filter(None, (re.sub(r"https?://\S+", "", l).strip() for l in lines)))[:1500]


def parse(html: str) -> dict:
    text = BeautifulSoup(html, "html.parser").get_text("\n", strip=True).replace(" ", " ").replace("’", "'")
    lines = [l.strip() for l in text.split("\n") if l.strip()]
    start = next(
        (i for i, l in enumerate(lines[:-1]) if TITLE.fullmatch(l) and _date(lines[i + 1].split(" - ")[-1])), None
    )
    end = next((i for i, l in enumerate(lines) if l.startswith(_END)), None)
    if start is None or end is None or lines[start + 2] != f"{_OPEN}:":
        raise FormatChanged("Classroom summary layout was not recognized")
    sent = date.fromisoformat(_date(lines[start + 1].split(" - ")[-1]))
    body, courses = lines[start + 3 : end], []
    while body and not re.match(r"(Missing from|Due in) ", body[0]) and body[0] not in courses:
        if len(body) > 1 and _NEW.match(body[1]) and body[0] in courses:
            break
        courses.append(body.pop(0))
    work, posts, section, course, held = [], [], None, None, []
    for n, line in enumerate(body):
        upcoming = body[n + 1] if n + 1 < len(body) else ""
        if not held and re.match(r"Missing from ", line):
            section = "missing"
        elif not held and re.match(r"Due in ", line):
            section = "soon"
        elif not held and line in courses:
            course = line
            if not _NEW.match(upcoming) and section not in ("missing", "soon"):
                raise FormatChanged("Classroom summary has an unknown section")
        elif not held and _NEW.match(line):
            section = _NEW.match(line)[1].lower()
        elif not held and line == _OPEN:
            raise FormatChanged("Classroom item has no title")
        elif not held and _POSTED.match(line):
            if work and work[-1]["posted"] is None and work[-1]["section"] == "new":
                work[-1]["posted"] = _date(_POSTED.match(line)[1])
            elif not (posts and posts[-1]["posted"] is None):
                raise FormatChanged("Classroom post has no text")
            else:
                posts[-1]["posted"] = _date(_POSTED.match(line)[1])
        elif section in ("announcement", "material"):
            if line == _OPEN or _POSTED.match(line):
                posts.append(
                    {
                        "course": course,
                        "kind": section,
                        "text": _tidy(held),
                        "posted": _date(_POSTED.match(line)[1]) if line != _OPEN else None,
                    }
                )
                held = []
            else:
                held.append(line)
        elif line == _OPEN:
            due = next((d for d in (_due(l, sent) for l in reversed(held[1:])) if d), None)
            if section in ("missing", "soon") and not due:
                raise FormatChanged("Classroom item has no due date")
            work.append(
                {
                    "course": course,
                    "title": held[0][:300],
                    "due": due,
                    "posted": None,
                    "section": section if section in ("missing", "soon") else "new",
                }
            )
            held = []
        elif section and course:
            held.append(line)
        else:
            raise FormatChanged("Classroom summary has an unknown section")
    if held:
        raise FormatChanged("Classroom summary ended unexpectedly")
    return {"student": TITLE.fullmatch(lines[start])[1].strip(), "date": sent.isoformat(), "work": work, "posts": posts}
