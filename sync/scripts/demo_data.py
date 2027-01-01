"""Fill a test copy of the app with an invented three-kid family. Refuses to touch a real installation."""

import os
import sys
from datetime import datetime, timedelta
from pathlib import Path

if not os.environ.get("FAMILY_HUB_HOME"):
    sys.exit("Set FAMILY_HUB_HOME to an empty test folder first.")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import household
import pipeline
from llm.runner import WITHHELD, WITHHELD_ACTION
from runstate import CHICAGO, RunState
from store.local import Local

HOME = os.environ["FAMILY_HUB_HOME"]
from tests.test_household import FAMILY
from tests.test_three_kids import mails

os.environ["FAMILY_HUB_HOME"] = HOME
home = Path(HOME)
students, config = household.save(FAMILY | {"familyCalendar": True}, home / "family.json")
store, today = Local(home / "data"), datetime.now(CHICAGO)
date = lambda days: (today + timedelta(days=days)).date().isoformat()

# name, teacher, first-quarter grade, percent 29 days ago and today
CLASSES = [
    ("GEOMETRY", "RIVERA, ANA", "B", 81.0, 86.5),
    ("CHEMISTRY", "OKAFOR, BEN", "B-", 84.0, 78.2),
    ("WORLD LITERATURE", "LINDQVIST, MAY", "A-", 90.5, 92.3),
    ("SPANISH 2", "MORENO, LUIS", "A", 93.0, 95.1),
    ("WORLD HISTORY", "HAYES, TOM", "B+", 87.0, 88.4),
    ("CERAMICS", "DOE, JANE", "A", 96.0, 97.0),
]
WORK = {
    "GEOMETRY": ["Triangle proofs", "Unit 4 quiz", "Similarity worksheet"],
    "CHEMISTRY": ["Lab report: density", "Mole practice", "Bonding quiz"],
    "WORLD LITERATURE": ["Chapter 6 response", "Vocabulary 5"],
    "SPANISH 2": ["Oral check-in", "Past tense packet"],
    "WORLD HISTORY": ["Map quiz", "Source analysis"],
    "CERAMICS": ["Pinch pot", "Glaze journal"],
}
LATE = {"Lab report: density", "Source analysis"}


def letter(percent: float) -> str:
    base = "ABCD"[min(3, max(0, int((99.9 - percent) // 10)))]
    return base + ("+" if percent % 10 >= 7 else "-" if percent % 10 < 3 else "")


def book(back: int) -> dict:
    """The invented gradebook as it stood some days ago."""
    out = {"current_terms": ["Q2", "SM1"], "courses": [], "missing": [], "details": []}
    for n, (name, teacher, first, start, end) in enumerate(CLASSES, 1):
        percent = round(end + (start - end) * back / 29, 1)
        out["courses"].append(
            {
                "id": str(n),
                "section": "1",
                "course": name,
                "period": str(n),
                "teacher": teacher,
                "grades": {"Q1": first, "Q2": letter(percent)},
            }
        )
        items = []
        for k, title in enumerate(WORK[name]):
            due, late = date(-4 - 5 * k - n % 3), title in LATE
            if due > date(-back):
                continue
            items.append(
                {
                    "id": f"{n}{k}",
                    "due": due,
                    "title": title,
                    "category": "Classwork",
                    "mark": None if late else letter(percent),
                    "percent": None if late else percent,
                    "points": None if late else round(percent / 5),
                    "possible": 20.0,
                    "counts": True,
                    "absent": None,
                    "status": "missing" if late else "graded",
                }
            )
            if late:
                out["missing"].append(
                    {
                        "id": f"{n}{k}",
                        "due": due,
                        "term": "Q2",
                        "title": title,
                        "course": name,
                        "category": "Classwork",
                        "possible": 20.0,
                        "absent": None,
                    }
                )
        out["details"].append(
            {
                "id": str(n),
                "section": "1",
                "term": "Q2",
                "grade": letter(percent),
                "percent": percent,
                "score": None,
                "score_max": None,
                "categories": [
                    {"name": "Tests", "weight": 60.0, "percent": percent},
                    {"name": "Classwork", "weight": 40.0, "percent": percent},
                ],
                "assignments": items,
            }
        )
    return out | {"missing_count": len(out["missing"])}


for back in range(29, -1, -1):
    now = today - timedelta(days=back)
    pipeline.save_skyward(store, "ava", book(back), now)
    pipeline.save_mail(store, pipeline.read_mail(mails("Benjamin D.") + mails("Calvin D."), students), now)
    pipeline.save_status(store, {s: None for s in household.sources(students, config)}, now, students)
    for student, profile in students.items():
        pipeline.derive(store, student, profile, now)
event = lambda days, time, title, kind, end=None: {
    "date": date(days),
    "end": end and date(end),
    "time": time,
    "title": title,
    "kind": kind,
    "source": "School",
}
for student, profile in students.items():
    store.write(
        student,
        "meta",
        {
            "calendar": {
                "asOf": today.isoformat(),
                "events": [
                    e | {"source": profile["school"]}
                    for e in (
                        event(1, "7:00 PM", "Winter concert", "event"),
                        event(3, None, "Late start", "schedule"),
                        event(5, None, "Winter break", "closed", 12),
                        event(15, "6:30 PM", "Family night", "event"),
                    )
                ],
            }
        },
    )
store.write(
    "ava",
    "meta",
    {
        "classroom": {
            "asOf": date(0),
            "posts": [],
            "items": [
                {
                    "course": "Geometry",
                    "title": "Circles problem set",
                    "due": date(1),
                    "firstSeen": date(-2),
                    "missing": False,
                },
                {
                    "course": "World Literature",
                    "title": "Essay draft",
                    "due": date(3),
                    "firstSeen": date(-3),
                    "missing": False,
                },
                {
                    "course": "Chemistry",
                    "title": "Read section 5.2",
                    "due": date(4),
                    "firstSeen": date(-1),
                    "missing": False,
                },
            ],
        }
    },
)
store.write(
    "parents",
    "meta",
    {
        "family_calendar": {
            "asOf": today.isoformat(),
            "events": [
                {"date": date(1), "end": None, "time": "4:00 PM", "title": "Dentist"},
                {"date": date(6), "end": None, "time": "2:00 PM", "title": "Visit grandparents"},
            ],
        }
    },
)
note = lambda student, sender, subject, summary, action=None, due=None, events=(), back=1: {
    "student": student,
    "summary": summary,
    "action": action,
    "due": due,
    "from": sender,
    "subject": subject,
    "received": (today - timedelta(days=back)).isoformat(),
    "threadId": "t",
    "mailbox": config["gmail"],
    "replied": False,
    "events": list(events),
}
store.write(
    "parents",
    "messages",
    {
        "a": note(
            "ava",
            "Ana Rivera",
            "Geometry help sessions",
            "Geometry help is open before school on Tuesdays and Thursdays. Ava can bring questions about circles.",
        ),
        "b": note(
            "ava",
            "Ben Okafor",
            "Missing lab report",
            "The density lab report hasn't been turned in. It can still be submitted for partial credit.",
            "Ask Ava to turn in the lab report.",
            date(2),
            back=0,
        ),
        "c": note(
            "ava",
            "Jane Doe",
            "Ceramics show",
            "Student work will be on display in the main hall, and families are welcome.",
            None,
            None,
            [{"date": date(15), "time": "6:00 PM", "title": "Ceramics show"}],
            3,
        ),
        "d": note(
            "cal",
            "Ann Roe",
            "Museum field trip",
            "Cal's class is visiting the science museum.",
            "Sign the permission form.",
            date(2),
        ),
        "e": note(
            "ben",
            "Lee Park",
            "Band trip",
            "The band is going to the spring festival.",
            "Pay the $25 band trip fee.",
            date(1),
        ),
        "f": note("ava", "Sam Cole", "Checking in", WITHHELD, WITHHELD_ACTION, date(3)),
    },
)
state = RunState(home / "runs.json")
for name in household.sources(students, config):
    state.record(name, today, ok=True)  # nothing is due, so the demo never contacts anyone
print("Invented family ready:", ", ".join(p["name"] for p in students.values()))
