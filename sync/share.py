"""Kid links: each student's own data, copied to a document whose name is a long secret.

Anyone with the link can read that one copy, and nothing else. It never holds parents-only
material: no email summaries and no family calendar. Rotate a key to turn an old link off.
"""
import secrets
from datetime import datetime

import keychain
from runstate import CHICAGO

SNAPSHOTS = 31


def new_key() -> str:
    return secrets.token_urlsafe(32)


def key_for(student: str) -> str:
    name = f"kid-link-{student}"
    try:
        return keychain.load(name)
    except keychain.SecretUnavailable:
        key = new_key()
        keychain.store(name, key)
        return key


def build(store, student: str, now: datetime | None = None) -> dict:
    snapshots = store.collection(student, "daily_snapshots")
    return {
        "student": student, "updated": (now or datetime.now(CHICAGO)).isoformat(),
        "state": store.get(student, "meta", "current_state"), "status": store.get(student, "meta", "sync_status") or {"sources": {}},
        "classroom": store.get(student, "meta", "classroom"), "calendar": store.get(student, "meta", "calendar"),
        "assignments": [{"id": k, **v} for k, v in store.collection(student, "assignments").items()],
        "snapshots": [snapshots[d] for d in sorted(snapshots, reverse=True)[:SNAPSHOTS]]}


def publish(store, students, now: datetime | None = None) -> None:
    for student in students:
        if store.get(student, "meta", "current_state"):
            store.publish(key_for(student), build(store, student, now))
