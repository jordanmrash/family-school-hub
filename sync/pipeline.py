"""Parsed reports → stored records → the summary the website reads."""

import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from parsers import FormatChanged, classroom, powerschool, skyward_alerts
from parsers.router import address_of, route
from runstate import CHICAGO
from store import merge


def uses(students: dict) -> dict:
    """Which sources each page depends on."""
    kids = {
        s: (
            "gmail",
            "calendar",
            *(("skyward",) if p["portal"] == "skyward" else ()),
            *(("canvas",) if p.get("canvas") else ()),
        )
        for s, p in students.items()
    }
    return kids | {"parents": ("summaries", "family")}


@dataclass
class KidMail:
    summary: dict | None = None
    reports: dict = field(default_factory=dict)  # by course; the newest wins
    attendance: dict = field(default_factory=dict)  # date → notes


@dataclass
class MailResult:
    mail: dict = field(default_factory=dict)  # student → KidMail
    errors: list = field(default_factory=list)


def _only(matches: list, what: str) -> str:
    """Never guess: a report must belong to exactly one of this family's kids."""
    if len(matches) != 1:
        raise FormatChanged(f"{what} names more than one kid" if matches else f"{what} is for an unexpected student")
    return matches[0]


def _named(text: str, students: dict, portal: str) -> list:
    return [
        s
        for s, p in students.items()
        if p["portal"] == portal and re.search(rf"(?<!\w){re.escape(p['portalName'])}(?!\w)", text)
    ]


def _first(name: str) -> str:
    return (name.split() or [""])[0].upper()


def read_mail(emails, students) -> MailResult:
    out = MailResult()
    for mail in sorted(emails, key=lambda m: m.received_ms):  # newest last, so it wins
        kind = route(mail.sender, mail.subject)
        try:
            if kind.startswith("ps_"):
                student = _only(_named(mail.text, students, "powerschool"), "report")
                kid = out.mail.get(student, KidMail())
                if kind == "ps_progress":
                    report = powerschool.parse_progress(mail.text)
                    kid.reports[report["course"]] = report
                elif kind == "ps_summary":
                    kid.summary = powerschool.parse_summary(mail.text)
                else:
                    days = defaultdict(list)
                    for e in powerschool.parse_attendance(mail.text)["entries"]:
                        days[e["date"]].append({"period": e["period"], "note": e["code"]})
                    kid.attendance = dict(days)
                out.mail[student] = kid
            elif kind == "sky_attendance":
                day = datetime.fromtimestamp(mail.received_ms / 1000, CHICAGO).date().isoformat()
                found = skyward_alerts.parse_attendance(mail.text)
                student = _only(
                    [
                        s
                        for s, p in students.items()
                        if p["portal"] == "skyward" and _first(p["portalName"]) == _first(found["student"])
                    ],
                    "attendance",
                )
                out.mail.setdefault(student, KidMail()).attendance[day] = found["entries"]
        except FormatChanged as error:
            out.errors.append(f"{kind}: {error}")
    return out


@dataclass
class ClassroomResult:
    digests: list = field(default_factory=list)  # (student, parsed summary), oldest first
    errors: list = field(default_factory=list)


def read_classroom(emails, students, forwarders=()) -> ClassroomResult:
    out = ClassroomResult()
    for mail in emails:
        if address_of(mail.sender) not in {"no-reply@classroom.google.com", *forwarders}:
            continue
        try:
            found = classroom.parse(mail.html)
            first = _first(found["student"])
            matches = [
                s
                for s, p in students.items()
                if first in {_first(n) for n in (p["portalName"], p["name"], *p.get("alsoCalled", []))}
            ]
            if len(matches) > 1:
                matches = [s for s in matches if students[s]["upcoming"] == "classroom"]
            student = _only(matches, "Classroom summary")
            out.digests.append((student, found))
        except FormatChanged as error:
            out.errors.append(str(error))
    out.digests.sort(key=lambda d: d[1]["date"])
    return out


def _today(now) -> str:
    return now.astimezone(CHICAGO).date().isoformat()


def save_mail(store, found: MailResult, now) -> None:
    for student, kid in found.mail.items():
        if kid.attendance:
            store.write(student, "attendance", {d: {"date": d, "entries": e} for d, e in kid.attendance.items()})
        if kid.summary:
            reports = list(kid.reports.values())
            courses, work = merge.from_powerschool(kid.summary, reports)
            covered = {merge.slug(r["course"]) for r in reports}
            old = {k: v for k, v in store.collection(student, "assignments").items() if v["courseId"] in covered}
            store.write(
                student,
                "assignments",
                merge.reconcile(old, work, "powerschool", {r["term"] for r in reports}, _today(now)),
            )
            store.write(student, "meta", {"grades": {"asOf": kid.summary["as_of"], "courses": courses}})


def save_classroom(store, found: ClassroomResult, now) -> None:
    """Keep one running list per student: new work is only announced once, so it must be remembered."""
    for student in {s for s, _ in found.digests}:
        doc = store.get(student, "meta", "classroom") or {"asOf": "", "items": [], "posts": []}
        items = {(i["course"], i["title"]): i for i in doc["items"]}
        posts = {(p["course"], p["posted"], p["text"]): p for p in doc["posts"]}
        for digest in (d for s, d in found.digests if s == student and d["date"] >= doc["asOf"]):
            doc["asOf"] = digest["date"]
            missing = {(w["course"], w["title"]) for w in digest["work"] if w["section"] == "missing"}
            for w in digest["work"]:
                key = (w["course"], w["title"])
                old = items.get(key, {})
                items[key] = {
                    "course": w["course"],
                    "title": w["title"],
                    "due": w["due"] or old.get("due"),
                    "firstSeen": old.get("firstSeen", digest["date"]),
                }
            for key, item in items.items():
                item["missing"] = key in missing
            posts |= {(p["course"], p["posted"], p["text"]): p for p in digest["posts"]}
        oldest = (date.fromisoformat(doc["asOf"]) - timedelta(days=14)).isoformat()
        store.write(
            student,
            "meta",
            {
                "classroom": {
                    "asOf": doc["asOf"],
                    "items": [i for i in items.values() if (i["due"] or i["firstSeen"]) >= oldest],
                    "posts": [p for p in posts.values() if (p["posted"] or doc["asOf"]) >= oldest],
                }
            },
        )


def save_canvas(store, student: str, work: list[dict], now) -> None:
    """Canvas sends everything that is coming up each time, so the new list replaces the old one."""
    store.write(
        student,
        "meta",
        {
            "canvas": {
                "asOf": _today(now),
                "posts": [],
                "items": [w | {"firstSeen": _today(now), "missing": False} for w in work],
            }
        },
    )


def save_skyward(store, student: str, book: dict, now) -> None:
    courses, work = merge.from_skyward(book)
    records = merge.reconcile(
        store.collection(student, "assignments"), work, "skyward", set(book["current_terms"]), _today(now)
    )
    store.write(student, "assignments", records)
    store.write(student, "meta", {"grades": {"asOf": _today(now), "courses": courses}})


def save_status(store, results: dict, now, students: dict) -> None:
    """results: source → None if it worked, else a short error. Sources not run are left as they were."""
    for student, needed in uses(students).items():
        if not set(needed) & set(results):
            continue
        sources = dict((store.get(student, "meta", "sync_status") or {}).get("sources", {}))
        for name in set(needed) & set(results):
            error = results[name]
            last = now.isoformat() if error is None else sources.get(name, {}).get("lastSuccess")
            sources[name] = {
                "lastAttempt": now.isoformat(),
                "lastSuccess": last,
                "error": error,
                "stale": error is not None,
            }
        store.write(student, "meta", {"sync_status": {"sources": sources}})


def derive(store, student: str, profile: dict, now) -> None:
    today, month_ago = _today(now), _today(now - timedelta(days=30))
    grades = store.get(student, "meta", "grades")
    if not grades:
        return
    status = store.get(student, "meta", "sync_status") or {"sources": {}}
    work = store.collection(student, "assignments").values()
    attendance = sorted(
        (a for d, a in store.collection(student, "attendance").items() if d >= month_ago),
        key=lambda a: a["date"],
        reverse=True,
    )
    snapshot = {
        "date": today,
        "gradesAsOf": grades["asOf"],
        "pastDue": sum(w["status"] == "past_due" for w in work),
        "courses": {
            c["courseId"]: {"grade": c["grade"], "percent": c["percent"], "score": c["score"]}
            for c in grades["courses"]
        },
        "staleSources": sorted(n for n, s in status["sources"].items() if s["stale"]),
    }
    store.write(student, "daily_snapshots", {today: snapshot})
    earlier = merge.week_ago(store.collection(student, "daily_snapshots"), today)
    store.write(
        student,
        "meta",
        {
            "current_state": {
                "lastUpdated": now.isoformat(),
                "profile": {k: profile[k] for k in ("name", "school", "grade", "source", "upcoming") if k in profile},
                "gradesAsOf": grades["asOf"],
                "courses": grades["courses"],
                "kpis": {"pastDue": snapshot["pastDue"], "ungraded": sum(w["status"] == "ungraded" for w in work)},
                "weekAgo": earlier,
                "attendance": attendance,
            }
        },
    )
