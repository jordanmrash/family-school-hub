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
from runstate import CHICAGO, RunState
from store.local import Local

HOME = os.environ["FAMILY_HUB_HOME"]
from tests.test_household import FAMILY
from tests.test_merge import BOOK
from tests.test_three_kids import mails

os.environ["FAMILY_HUB_HOME"] = HOME
home = Path(HOME)
students, config = household.save(FAMILY | {"familyCalendar": True}, home / "family.json")
store, today = Local(home / "data"), datetime.now(CHICAGO)
for back in range(9, -1, -1):
    now = today - timedelta(days=back)
    pipeline.save_skyward(store, "ava", BOOK, now)
    pipeline.save_mail(store, pipeline.read_mail(mails("Benjamin D.") + mails("Calvin D."), students), now)
    pipeline.save_status(store, {s: None for s in household.sources(students, config)}, now, students)
    for student, profile in students.items():
        pipeline.derive(store, student, profile, now)
day = (today + timedelta(days=2)).date().isoformat()
for student, profile in students.items():
    store.write(student, "meta", {"calendar": {"asOf": today.isoformat(), "events": [
        {"date": day, "end": None, "time": "7:00 PM", "title": "Winter concert", "kind": "event", "source": profile["school"]}]}})
store.write("parents", "meta", {"family_calendar": {"asOf": today.isoformat(), "events": [{"date": day, "end": None, "time": "4:00 PM", "title": "Dentist"}]}})
store.write("parents", "messages", {"m": {"student": "cal", "summary": "Cal's class visits the museum.", "action": "Sign the permission form.", "due": day, "from": "Ann Roe",
            "subject": "Field trip", "received": today.isoformat(), "threadId": "t", "mailbox": config["gmail"], "replied": False, "events": []}})
state = RunState(home / "runs.json")
for name in household.sources(students, config):
    state.record(name, today, ok=True)  # nothing is due, so the demo never contacts anyone
print("Invented family ready:", ", ".join(p["name"] for p in students.values()))
