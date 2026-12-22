"""Kid links: a copy of one student's own data, with nothing parents-only."""
import share
from tests.test_pipeline import FakeStore


def filled():
    store = FakeStore()
    store.write("ava", "meta", {"current_state": {"profile": {"name": "J"}}, "sync_status": {"sources": {}}, "classroom": {"asOf": "x"},
                                "calendar": {"events": [{"title": "Break"}]}})
    store.write("ava", "assignments", {"a": {"title": "Bowl"}})
    store.write("ava", "daily_snapshots", {f"2026-12-{d:02d}": {"date": f"2026-12-{d:02d}"} for d in range(1, 40) if d <= 31})
    store.write("parents", "messages", {"m": {"summary": "private"}})
    store.write("ben", "meta", {"current_state": {"profile": {"name": "S"}}})
    return store


def test_copy_has_only_that_students_own_data():
    copy = share.build(filled(), "ava")
    assert set(copy) == {"student", "state", "status", "classroom", "calendar", "assignments", "snapshots", "updated"}
    assert copy["student"] == "ava" and copy["assignments"] == [{"id": "a", "title": "Bowl"}]
    assert len(copy["snapshots"]) == 31 and "private" not in str(copy) and "'S'" not in str(copy)


def test_publish_writes_under_the_secret_key(monkeypatch):
    store, written = filled(), {}
    monkeypatch.setattr(share, "key_for", lambda student: f"secret-{student}")
    store.publish = lambda key, doc: written.update({key: doc})
    share.publish(store, ["ava"])
    assert list(written) == ["secret-ava"] and written["secret-ava"]["student"] == "ava"


def test_new_key_is_long_and_random():
    a, b = share.new_key(), share.new_key()
    assert a != b and len(a) >= 32 and a.replace("-", "").replace("_", "").isalnum()
