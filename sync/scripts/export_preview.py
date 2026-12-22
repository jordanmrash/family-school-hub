"""Copy the website's data to git-ignored fixtures/preview.json for viewing the site locally."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import household
from store.firestore import Firestore

store = Firestore()
students, config = household.load()
data = {s: {"state": store.get(s, "meta", "current_state"), "status": store.get(s, "meta", "sync_status"),
            "snapshots": list(store.collection(s, "daily_snapshots").values()),
            "classroom": store.get(s, "meta", "classroom"), "calendar": store.get(s, "meta", "calendar"),
            "assignments": [{"id": k, **v} for k, v in store.collection(s, "assignments").items()]}
        for s in students}
mail = {"summaries": bool(config["model"]), "status": store.get("parents", "meta", "sync_status"),
        "messages": [{"id": k, **v} for k, v in store.collection("parents", "messages").items()]}
family = store.get("parents", "meta", "family_calendar")
if family:
    mail["family"] = family["events"]
out = Path(__file__).resolve().parents[2] / "fixtures"
out.mkdir(exist_ok=True)
(out / "preview.json").write_text(json.dumps({"students": data, "mail": mail}))
print({s: len(d["assignments"]) for s, d in data.items()}, "messages:", len(mail["messages"]))
