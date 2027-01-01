"""Readers for Skyward Family Access gradebook pages. Anything unexpected raises FormatChanged."""

import re
from datetime import datetime

from bs4 import BeautifulSoup

from parsers import FormatChanged, iso_date


def _text(node) -> str:
    return re.sub(r"\s+", " ", node.get_text(" ", strip=True)).strip()


def _cells(row) -> list:
    return row.find_all("td", recursive=False)


def check_student(html: str, name: str) -> None:
    """Refuse a page that shows anyone but this kid, so grades can't land on a sibling."""
    page = BeautifulSoup(html, "html.parser")
    label = page.select_one("#sf_StudentLabel")
    shown = {table["id"].split("_")[1] for table in page.select("table[id^=classDesc_]")}
    if len(shown) > 1:
        raise FormatChanged("Skyward shows more than one student; each kid needs their own Skyward sign-in")
    if not label or _text(label).upper().split()[:1] != name.upper().split()[:1]:
        raise FormatChanged("Skyward shows a different student than expected")


def parse_gradebook(html: str) -> dict:
    page = BeautifulSoup(html, "html.parser")
    courses = {}
    for table in page.select("table[id^=classDesc_]"):
        _, _, cid, _, section = table["id"].split("_", 4)
        rows = [_text(r) for r in table.find_all("tr")]
        period = re.match(r"Period (\w+)", rows[1]) if len(rows) == 3 else None
        if not period:
            raise FormatChanged("Skyward class block is in an unknown layout")
        courses[cid, section] = {
            "id": cid,
            "section": section,
            "course": rows[0],
            "period": period[1],
            "teacher": rows[2],
            "grades": {},
        }
    if not courses:
        raise FormatChanged("Skyward gradebook shows no classes")
    for link in page.select("a#showGradeInfo[data-lit]:not([data-subjid])"):  # subjid = skill score
        key = link.get("data-cni"), link.get("data-sec")
        if key not in courses:
            raise FormatChanged("Skyward grade belongs to an unknown class")
        if _text(link):
            courses[key]["grades"][link["data-lit"]] = _text(link)
    terms = [_text(th) for th in page.select("table[id^=grid_stuGradesGrid] th.sf_highlightYellow")]
    count = re.search(r"has (\d+) missing assignment", _text(page))
    return {
        "courses": list(courses.values()),
        "current_terms": list(dict.fromkeys(terms)),
        "missing_count": int(count[1]) if count else 0,
    }


def _assignment(row, category) -> dict:
    link = row.select_one("a#showAssignmentInfo")
    cells = _cells(row)
    points = re.fullmatch(r"(\*|[\d.]+) out of ([\d.]+)", _text(cells[4])) if len(cells) == 8 else None
    if not points:
        raise FormatChanged("Skyward assignment row is in an unknown layout")
    earned = None if points[1] == "*" else float(points[1])
    missing = cells[5].find("img") is not None
    return {
        "id": link["data-aid"],
        "due": datetime.strptime(_text(cells[0]), "%m/%d/%y").date().isoformat(),
        "title": _text(link),
        "category": category,
        "mark": _text(cells[2]) or None,
        "percent": float(_text(cells[3])) if _text(cells[3]) else None,
        "points": earned,
        "possible": float(points[2]),
        "counts": cells[6].find("img") is None,
        "absent": _text(cells[7]) or None,
        "status": "missing" if missing else "ungraded" if earned is None else "graded",
    }


def parse_detail(html: str) -> dict:
    dialog = BeautifulSoup(html, "html.parser").select_one("#gradeInfoDialog")
    summary = dialog and dialog.select_one("table[id^=grid_stuTermSummaryGrid_]")
    if not summary:
        raise FormatChanged("Skyward grade report did not open")
    _, _, _, cid, _, section = summary["id"].split("_", 5)
    head, values = summary.find_all("tr")[:2]
    term = re.match(r"(\w+) Grade", _text(head))
    cells = [_text(c) for c in _cells(values)]
    if not term or not cells:
        raise FormatChanged("Skyward grade summary is in an unknown layout")
    score = float(cells[1]) if len(cells) > 1 and re.fullmatch(r"[\d.]+", cells[1]) else None
    scale = re.search(r"\(out of ([\d.]+)\)", _text(head))
    if score is not None and not scale and "(%)" not in _text(head):
        raise FormatChanged("Skyward score is on an unknown scale")
    categories, assignments = [], []
    for row in dialog.select("table[id^=grid_stuAssignmentSummaryGrid_] tr"):
        if "sf_Section" in (row.get("class") or []):
            values = [_text(c) for c in _cells(row)]
            weight = re.search(r"weighted at ([\d.]+)%", values[1])
            name = re.sub(r"\s*weighted at.*", "", values[1])
            categories.append(
                {
                    "name": name,
                    "weight": float(weight[1]) if weight else None,
                    "percent": float(values[3]) if re.fullmatch(r"[\d.]+", values[3]) else None,
                }
            )
        elif row.select_one("a#showAssignmentInfo"):
            assignments.append(_assignment(row, categories[-1]["name"] if categories else None))
    return {
        "id": cid,
        "section": section,
        "term": term[1],
        "grade": cells[0] or None,
        "percent": None if scale else score,
        "score": score if scale else None,
        "score_max": float(scale[1]) if scale else None,
        "categories": categories,
        "assignments": assignments,
    }


def parse_missing(html: str) -> list[dict]:
    # Skyward keeps a hidden second copy of this table, so items are keyed by assignment ID.
    items = {}
    for row in BeautifulSoup(html, "html.parser").select("table[id^=grid_missAssignDialog] tr"):
        link = row.select_one("a#showAssignmentInfo")
        if not link:
            continue
        cells = [_text(c) for c in _cells(row)]
        due = re.fullmatch(r"(\d\d/\d\d/\d{4}) \((\w+)\)", cells[0])
        if not due or len(cells) != 7:
            raise FormatChanged("Skyward missing-work row is in an unknown layout")
        items[link["data-aid"]] = {
            "id": link["data-aid"],
            "due": iso_date(due[1]),
            "term": due[2],
            "title": cells[1],
            "course": cells[2],
            "category": cells[4],
            "possible": float(cells[5]),
            "absent": cells[6] or None,
        }
    return list(items.values())
