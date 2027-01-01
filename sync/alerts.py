"""What a family must not miss: homework due today or tomorrow, and payments, forms and slips from the email summaries.

The page and the pop-ups use this same list. Homework follows the same rules as ahead() in frontend/src/homework.ts.
Dismissing is kept apart for the parents and for each student, so one never changes what the other sees.
"""

import re
import threading
from datetime import date, datetime, time, timedelta

import homework
from household import SetupError
from llm.runner import WITHHELD_ACTION
from runstate import CHICAGO

SOON = 7  # a payment or form is shown this many days before it's due
UNDATED = 14  # one without a date is shown this long after its email came, the same as on the Communications tab
KEEP = 60  # days to remember what was dismissed or shown
MORNING, AFTERNOON, NIGHT = time(7), time(16), time(21)
AT_ONCE = 3  # named in one pop-up
# An email hidden as private is never described, and a pop-up, which anyone may see, doesn't name the kid either.
PRIVATE, PRIVATE_POPUP = "Open this private email in Gmail to see what it asks.", "A private email to open in Gmail"

# The summaries say what to do in a sentence, not what kind of thing it is, so the words decide.
PAY = re.compile(
    r"\$\s?\d|\b(pay(?! attention)|pays|paying|payments?|fees?|deposit|money|cash|dues|owed?|owes|buy|purchase|tuition|order(?! to\b)|(?:a|by|send) checks?|(?:lunch|account|meal|overdue|outstanding) balance|balance due)\b",
    re.I,
)
FORM = re.compile(
    r"\b(sign(?![\s-]*(?:up|in|on|out)\b)|signed|signing|signatures?|permission|consent|waivers?|slips?|forms?(?! (?:of|an?)\b)|paperwork|questionnaire)\b",
    re.I,
)

_lock = threading.Lock()


def clock() -> datetime:
    return datetime.now(CHICAGO)


def kinds(action: str, subject: str) -> list[str]:
    """Whether an email asks for money, a form, both or neither. The subject only counts when the action doesn't say."""
    for text in (action, subject):
        found = [kind for kind, words in (("payments", PAY), ("forms", FORM)) if words.search(text)]
        if found:
            return found
    return []


def _homework(store, kid: str, profile: dict, soon: set) -> list[dict]:
    saved = homework.read(store, kid)
    school = (store.get(kid, "meta", "canvas" if profile["canvas"] else "classroom") or {}).get("items", [])
    work = {f"c:{i['course']}:{i['title']}:{i['due'] or ''}": i for i in school if not i["missing"]} | {
        f"h:{key}": i for key, i in saved["added"].items()
    }
    return [
        {
            "id": f"{kid}/{key}",
            "kinds": ["homework"],
            "student": kid,
            "name": profile["name"],
            "title": i["title"],
            "note": i["course"],
            "due": i["due"],
        }
        for key, i in work.items()
        if i["due"] in soon and key not in saved["marks"]
    ]


def _email(store, kids: dict, choices: dict, now: datetime) -> list[dict]:
    today, found = now.date(), []
    for key, m in store.collection("parents", "messages").items():
        if not m.get("action") or (m["student"] != "both" and m["student"] not in kids):
            continue
        private = m["action"] == WITHHELD_ACTION
        asks = kinds(m["action"], m["subject"]) or (["private"] if private else [])
        if m["replied"] and "payments" not in asks:  # answering can settle a form, but it doesn't pay for anything
            continue
        current = (
            today <= date.fromisoformat(m["due"]) <= today + timedelta(SOON)
            if m["due"]
            else now - datetime.fromisoformat(m["received"]) < timedelta(UNDATED)
        )
        asks = [kind for kind in asks if choices[kind]]
        if current and asks:
            kid = None if m["student"] == "both" else m["student"]
            found.append(
                {
                    "id": f"parents/{key}",
                    "kinds": asks,
                    "student": kid,
                    "name": kid and kids[kid]["name"],
                    "title": PRIVATE if private else m["action"],
                    "note": f"Email from {m['from']}" + ("" if private else f": {m['subject']}"),
                    "due": m["due"],
                }
            )
    return found


def current(store, kids: dict, config: dict, shown: str | None, now: datetime) -> list[dict]:
    """The alerts to show now, most urgent first. shown is the student whose view is open: they get their own homework and nothing else."""
    choices, now = config["alerts"], now.astimezone(CHICAGO)
    if not choices["on"]:
        return []
    soon = {(now.date() + timedelta(n)).isoformat() for n in (0, 1)}
    found = [
        a
        for kid, profile in kids.items()
        if choices["homework"] and shown in (None, kid)
        for a in _homework(store, kid, profile, soon)
    ]
    if not shown and config["summaries"]:
        found += _email(store, kids, choices, now)
    seen = store.get(shown or "parents", "alerts", "seen") or {}

    def hidden(a: dict) -> bool:
        past = seen.get(a["id"])
        return (
            past is not None
            and past["due"] == a["due"]
            and (past["until"] is None or now < datetime.fromisoformat(past["until"]))
        )

    return sorted(
        (a for a in found if not hidden(a)),
        key=lambda a: (a["due"] or "9999", a["kinds"] == ["homework"], a["name"] or "~", a["title"]),
    )


def _back(due: str | None, now: datetime) -> datetime:
    """Remind me later means the next morning. For something due today that's too late, so it means this afternoon, or in two hours."""
    today = now.date()
    if now.hour >= 4 and due == today.isoformat():
        return max(datetime.combine(today, AFTERNOON, CHICAGO), now + timedelta(hours=2))
    return datetime.combine(today + timedelta(now.hour >= 4), MORNING, CHICAGO)


def _recent(entries: dict, today: date, when) -> dict:
    return {key: e for key, e in entries.items() if when(e) >= (today - timedelta(KEEP)).isoformat()}


def answer(store, kids: dict, config: dict, shown: str | None, key, action, now: datetime) -> dict:
    """Dismiss an alert or put it off. One that's already gone is left alone."""
    if not isinstance(key, str) or action not in ("dismiss", "later"):
        raise SetupError("Something went wrong. Please try again")
    owner, back, now = shown or "parents", None, now.astimezone(CHICAGO)
    with _lock:
        alert = next((a for a in current(store, kids, config, shown, now) if a["id"] == key), None)
        if alert:
            back = _back(alert["due"], now).isoformat() if action == "later" else None
            seen = _recent(store.get(owner, "alerts", "seen") or {}, now.date(), lambda e: e["at"])
            store.write(
                owner,
                "alerts",
                {"seen": seen | {key: {"due": alert["due"], "until": back, "at": now.date().isoformat()}}},
            )
    return {"alerts": current(store, kids, config, shown, now), "back": back}


def popups(store, kids: dict, config: dict, shown: str | None, now: datetime) -> list[str]:
    """What to pop up now: the afternoon before and the morning of the due date, each once, and never at night.

    A computer that was off at that time shows it when it's next on, if the evening isn't over."""
    now = now.astimezone(CHICAGO)
    if not config["alerts"]["popups"] or not MORNING <= now.time() < NIGHT:
        return []
    today, tomorrow = (now.date() + timedelta(n) for n in (0, 1))
    days = {today.isoformat(): "today"} | ({tomorrow.isoformat(): "tomorrow"} if now.time() >= AFTERNOON else {})
    with _lock:
        done = _recent(store.get("parents", "alerts", "popped") or {}, now.date(), lambda day: day)
        name = lambda a: f"{a['id']}|{a['due']}|{today}"
        new = [a for a in current(store, kids, config, shown, now) if a["due"] in days and name(a) not in done]
        if new:  # written down first: one that's lost is better than one that repeats
            store.write("parents", "alerts", {"popped": done | {name(a): today.isoformat() for a in new}})
    return [
        _sentence(word, group, bool(shown))
        for due, word in days.items()
        if (group := [a for a in new if a["due"] == due])
    ]


def _sentence(word: str, group: list[dict], own: bool) -> str:
    short = lambda text: text if len(text) <= 80 else text[:79].rstrip() + "…"
    names = [
        PRIVATE_POPUP
        if a["title"] == PRIVATE
        else short(a["title"].rstrip(". ")) + (f" ({a['name']})" if a["name"] and not own else "")
        for a in group[:AT_ONCE]
    ]
    return f"Due {word}: {', '.join(names)}" + (f" and {len(group) - AT_ONCE} more" if len(group) > AT_ONCE else "")
