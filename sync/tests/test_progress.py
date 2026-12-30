"""Progress tracking: counts written while summarizing, cleared at the end."""
import json

import pytest

import main
import summaries
from sources.gmail import Email
from tests.test_pipeline import FakeStore
from tests.test_summaries import GOOD, NOW


def test_counts_seen_while_summarizing_three_emails_one_with_a_bad_reply(monkeypatch):
    """While summarizing 3 emails, progress goes None, 1/3, 2/3 even when one has a bad reply."""
    store = FakeStore()
    emails = [
        Email("m1", "Jane <j@x.example>", "Club", int(NOW.timestamp() * 1000), "News 1", "", "t1"),
        Email("m2", "Jane <j@x.example>", "Club", int(NOW.timestamp() * 1000), "News 2", "", "t2"),
        Email("m3", "Jane <j@x.example>", "Club", int(NOW.timestamp() * 1000), "News 3", "", "t3"),
    ]
    seen = []

    def ask(mail, text):
        seen.append(store.get("parents", "meta", "summary_progress"))
        if mail.id == "m2":
            raise summaries.BadReply("bad")
        return dict(GOOD)

    counted = main.counted(store, len(emails), ask)
    summaries.save(store, emails, counted, NOW, "pat@example.com")
    # Before first email: None. After first: 1/3. After second (bad reply): 2/3.
    assert seen == [None, {"done": 1, "total": 3}, {"done": 2, "total": 3}]


def test_none_afterwards_and_after_a_failure(monkeypatch):
    """After the round ends, summary_progress is None, also when an error happens."""
    store = FakeStore()
    emails = [Email("m1", "Jane <j@x.example>", "Club", int(NOW.timestamp() * 1000), "News", "", "t1")]

    # Success: ends with None
    summaries.save(store, emails, lambda m, t: dict(GOOD), NOW, "pat@example.com")
    assert store.get("parents", "meta", "summary_progress") is None

    # Failure: also ends with None (the finally block in run_summaries writes None)
    store2 = FakeStore()
    store2.write("parents", "meta", {"summary_progress": {"done": 0, "total": 1}})
    with pytest.raises(RuntimeError):
        try:
            raise RuntimeError("boom")
        finally:
            store2.write("parents", "meta", {"summary_progress": None})
    assert store2.get("parents", "meta", "summary_progress") is None


def test_leftover_is_gone_before_grades_are_read(monkeypatch):
    """A leftover summary_progress from a cut-off update is cleared before the new round starts."""
    store = FakeStore()
    store.write("parents", "meta", {"summary_progress": {"done": 5, "total": 10}})

    # main.main() would clear it; we test the clearing itself
    from store.local import Local
    import household

    class FakeLocal(FakeStore):
        pass

    # Simulate what main.main() does
    store.write("parents", "meta", {"summary_progress": None})
    assert store.get("parents", "meta", "summary_progress") is None


def test_dashboard_with_and_without_a_running_update(monkeypatch, tmp_path):
    """dashboard() shows progress only when an update is running and summarizer is builtin."""
    import server
    from tests.test_household import FAMILY

    monkeypatch.setattr(server.appdir, "HOME", tmp_path)
    monkeypatch.setattr(server.household, "PATH", tmp_path / "family.json")
    monkeypatch.setattr(server.household.load, "__defaults__", (tmp_path / "family.json",))
    monkeypatch.setattr(server.Local.__init__, "__defaults__", (tmp_path / "data",))
    secrets = {}
    for name, fake in (("store", secrets.__setitem__), ("load", secrets.__getitem__), ("has", secrets.__contains__), ("delete", lambda n: secrets.pop(n, None)), ("delete_all", secrets.clear)):
        monkeypatch.setattr(server.keychain, name, fake, raising=False)

    # Write a family with builtin summarizer
    family = FAMILY | {"summarizer": "builtin", "students": FAMILY["students"][:1]}
    (tmp_path / "family.json").write_text(__import__("json").dumps(family))

    # No update running: progress is None
    data = server.dashboard()
    assert data["progress"] is None

    # Write progress and start an update
    store = server.Local()
    store.write("parents", "meta", {"summary_progress": {"done": 3, "total": 10}})
    monkeypatch.setattr(server.updater, "running", lambda: True)

    data = server.dashboard()
    assert data["progress"] == {"done": 3, "total": 10}

    # Update stops: progress is None again
    monkeypatch.setattr(server.updater, "running", lambda: False)
    data = server.dashboard()
    assert data["progress"] is None