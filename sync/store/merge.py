"""Turn parsed school reports into database records. Pure functions, no network."""

import hashlib
import re
from collections import Counter
from datetime import date, timedelta

STATUS = {"missing": "past_due"}  # only the grade source can say work is missing


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def from_skyward(book: dict) -> tuple[list, dict]:
    current = next((t for t in book["current_terms"] if t.startswith("Q")), None)
    terms = {}
    for d in book["details"]:
        terms.setdefault((d["id"], d["section"]), {})[d["term"]] = d
    courses, work, by_name = [], {}, {}
    for c in book["courses"]:
        mine = terms.get((c["id"], c["section"]), {})
        d = mine.get(current) or next(iter(mine.values()), {})
        cid = f"skyward-{c['id']}-{c['section']}"
        by_name[c["course"]] = cid
        courses.append(
            {
                "courseId": cid,
                "name": c["course"],
                "teacher": c["teacher"],
                "period": c["period"],
                "term": d.get("term"),
                "grade": d.get("grade"),
                "percent": d.get("percent"),
                "score": d.get("score"),
                "scoreMax": d.get("score_max"),
                "grades": c["grades"],
                "categories": d.get("categories", []),
                **(
                    {
                        "terms": {
                            t: {
                                "grade": x["grade"],
                                "percent": x["percent"],
                                "score": x["score"],
                                "scoreMax": x["score_max"],
                                "categories": x["categories"],
                            }
                            for t, x in mine.items()
                        }
                    }
                    if len(mine) > 1
                    else {}
                ),
            }
        )
        for a in d.get("assignments", []):
            work[f"skyward-{a['id']}"] = {
                "source": "skyward",
                "courseId": cid,
                "course": c["course"],
                "term": d["term"],
                "title": a["title"],
                "date": a["due"],
                "category": a["category"],
                "mark": a["mark"],
                "points": a["points"],
                "possible": a["possible"],
                "counts": a["counts"],
                "absent": a["absent"],
                "status": STATUS.get(a["status"], a["status"]),
            }
    for m in book["missing"]:  # includes earlier terms
        work.setdefault(
            f"skyward-{m['id']}",
            {
                "source": "skyward",
                "courseId": by_name.get(m["course"]),
                "course": m["course"],
                "term": m["term"],
                "title": m["title"],
                "date": m["due"],
                "category": m["category"],
                "mark": None,
                "points": None,
                "possible": m["possible"],
                "counts": True,
                "absent": m["absent"],
                "status": "past_due",
            },
        )
    return courses, work


def from_powerschool(summary: dict, reports: list[dict]) -> tuple[list, dict]:
    by_course = {r["course"]: r for r in reports}
    courses, work = [], {}
    for c in summary["courses"]:
        r = by_course.get(c["course"], {})
        term = r.get("term")
        courses.append(
            {
                "courseId": slug(c["course"]),
                "name": c["course"],
                "teacher": c["teacher"],
                "period": c["period"],
                "term": term,
                "grade": c["grade"],
                "percent": None,
                "score": None,
                "scoreMax": None,
                "grades": {term: c["grade"]} if term and c["grade"] else {},
                "categories": [],
                "absences": c["absences"],
                "tardies": c["tardies"],
            }
        )
    for r in reports:
        titles = Counter(slug(a["title"]) for a in r["assignments"])
        for a in r["assignments"]:
            parts = [slug(r["course"]), r["term"], slug(a["title"])]
            if titles[parts[2]] > 1:
                parts.append(a["date"])
            key = "ps-" + hashlib.sha1("|".join(parts).encode()).hexdigest()[:20]
            work[key] = {
                "source": "powerschool",
                "courseId": slug(r["course"]),
                "course": r["course"],
                "term": r["term"],
                "title": a["title"],
                "date": a["date"],
                "category": None,
                "mark": a["mark"],
                "points": a["points"],
                "possible": a["possible"],
                "counts": not a["exempt"],
                "absent": None,
                "status": STATUS.get(a["status"], a["status"]),
            }
    return courses, work


def reconcile(old: dict, new: dict, source: str, terms: set, today: str) -> dict:
    """Records to write: everything seen now, plus earlier items the school stopped listing."""
    out = {k: v | {"firstSeen": old.get(k, {}).get("firstSeen", today), "lastSeen": today} for k, v in new.items()}
    for key, item in old.items():
        if key in new or item.get("source") != source or item["status"] == "not_listed":
            continue
        if item["status"] == "past_due" or item["term"] in terms:
            out[key] = item | {"status": "not_listed"}
    return out


def week_ago(snapshots: dict, today: str):
    limit = (date.fromisoformat(today) - timedelta(days=7)).isoformat()
    days = [d for d in snapshots if d <= limit]
    return snapshots[max(days)] if days else None
