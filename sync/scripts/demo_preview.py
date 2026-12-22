"""Fill fixtures/preview.json with an invented three-kid family, to view the website without real data."""
import json
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "sync"))
import household
import pipeline
from runstate import CHICAGO
from tests.test_merge import BOOK
from tests.test_pipeline import FakeStore
from tests.test_three_kids import mails

students, config = household.load(ROOT / "config" / "family.example.json")
store, today = FakeStore(), datetime.now(CHICAGO)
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
message = {"id": "m", "student": "cal", "summary": "Cal's class visits the museum.", "action": "Sign the permission form.", "due": day, "from": "Ann Roe",
           "subject": "Field trip", "received": today.isoformat(), "threadId": "t", "mailbox": "pat.doe@example.com", "replied": False, "events": []}
data = {s: {"state": store.get(s, "meta", "current_state"), "status": store.get(s, "meta", "sync_status"), "classroom": None,
            "calendar": store.get(s, "meta", "calendar"), "snapshots": list(store.collection(s, "daily_snapshots").values()),
            "assignments": [{"id": k, **v} for k, v in store.collection(s, "assignments").items()]} for s in students}
out = ROOT / "fixtures"
out.mkdir(exist_ok=True)
(out / "preview.json").write_text(json.dumps({"students": data, "mail": {
    "summaries": True, "status": store.get("parents", "meta", "sync_status"), "messages": [message]}}))
print("Invented family ready:", ", ".join(p["name"] for p in students.values()))
