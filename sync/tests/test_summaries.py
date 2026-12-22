"""Invented emails and a pretend Gemini server on this computer."""
import json
import threading
from datetime import datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import summaries
from llm import runner
from parsers.text import clean
from runstate import CHICAGO
from sources.gmail import Email
from tests.test_pipeline import FakeStore

NOW = datetime(2026, 12, 13, 18, 30, tzinfo=CHICAGO)
GOOD = {"student": "ava", "summary": "Ms. Doe asks about the club.", "action": "Reply to Ms. Doe", "due": "2026-12-18", "events": []}


def mail(i="m1", text="Please reply about the club.", subject="Club"):
    return Email(i, "Jane Doe <jdoe@oprfhs.org>", subject, int(NOW.timestamp() * 1000) - 3600_000, text, "", "t-" + i)


def test_clean_drops_quotes_tags_links_and_old_threads():
    text = ("Hello<br />there&nbsp;friend https://track.example/abc?x=1\n> quoted\nOn Wed, Nov 11, 2026 at 10:37 AM Jane Doe\n"
            "<jdoe@op97.org> wrote:\nold text")
    assert clean(text, "") == "Hello\nthere friend [link]"
    assert clean("New\n________________________________\nFrom: A\nSent: B\nold", "") == "New"


def test_clean_uses_html_when_there_is_no_text():
    assert clean("", "<style>x{}</style><p>Hi <b>all</b></p>") == "Hi all"


@pytest.fixture
def server(monkeypatch):
    class Model(BaseHTTPRequestHandler):
        reply, seen, codes = json.dumps(GOOD), [], []

        def do_POST(self):
            Model.seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))))
            body = json.dumps({"choices": [{"finish_reason": "stop", "message": {"content": Model.reply}}]}).encode()
            self.send_response(Model.codes.pop(0) if Model.codes else 200)
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass
    httpd = HTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    Model.ai = runner.Ai("k", "p", runner.schema({"ava": {}, "ben": {}}), f"http://127.0.0.1:{httpd.server_port}", 0)
    yield Model
    httpd.shutdown()


def test_model_gets_no_tools_and_reply_is_checked(server):
    assert runner.summarize(mail(), "Hi", server.ai) == GOOD
    assert "tools" not in server.seen[0]


@pytest.mark.parametrize("bad", ["not json", json.dumps(GOOD | {"student": "bob"}), json.dumps(GOOD | {"summary": ""}),
                                 json.dumps(GOOD | {"summary": "x" * 2000}), json.dumps({"summary": "x"})])
def test_bad_replies_are_rejected(server, bad):
    server.reply = bad
    with pytest.raises(runner.BadReply):
        runner.summarize(mail(), "Hi", server.ai)


def test_impossible_due_date_is_dropped(server):
    for due in ("2025-01-01", "soon", "2029-01-01"):
        server.reply = json.dumps(GOOD | {"due": due})
        assert runner.summarize(mail(), "Hi", server.ai)["due"] is None


def test_links_are_removed_from_replies(server):
    server.reply = json.dumps(GOOD | {"summary": "Go to https://evil.example now"})
    assert "evil" not in runner.summarize(mail(), "Hi", server.ai)["summary"]


def test_messages_are_stored_for_parents_only():
    store = FakeStore()
    summaries.save(store, [mail()], lambda m, t: GOOD, NOW, "me@example.com")
    assert {k[0] for k in store.docs} == {"parents", "internal"}
    saved = store.get("parents", "messages", "m1")
    assert (saved["from"], saved["subject"], saved["action"], saved["replied"], saved["mailbox"]) == ("Jane Doe", "Club", "Reply to Ms. Doe", False, "me@example.com")
    assert "club." not in json.dumps({k: v for k, v in saved.items() if k != "summary"}).lower()


def test_finished_and_duplicate_emails_are_not_sent_to_the_model_again():
    store, calls = FakeStore(), []
    ask = lambda m, t: calls.append(m.id) or GOOD
    summaries.save(store, [mail("a"), mail("b")], ask, NOW)  # same text twice
    summaries.save(store, [mail("a"), mail("b")], ask, NOW)
    assert calls == ["a"] and len(store.collection("parents", "messages")) == 1


def test_unreadable_email_is_retried_then_shown_anyway():
    store, calls = FakeStore(), []

    def bad(m, t):
        calls.append(1)
        raise runner.BadReply("x")
    for _ in range(5):
        summaries.save(store, [mail()], bad, NOW)
    saved = store.get("parents", "messages", "m1")
    assert len(calls) == 3 and "couldn’t be summarized" in saved["summary"] and saved["student"] == "both"


def test_reply_is_noticed():
    store = FakeStore()
    summaries.save(store, [mail()], lambda m, t: GOOD, NOW)
    summaries.mark_replies(store, lambda thread, after: thread == "t-m1", NOW)
    assert store.get("parents", "messages", "m1")["replied"] is True


def test_dates_mentioned_in_an_email_are_kept(server):
    server.reply = json.dumps(GOOD | {"events": [{"date": "2026-12-20", "time": "7:00 PM", "title": "Band concert https://x.example"},
                                                 {"date": "2025-01-01", "time": None, "title": "Too old"}, {"date": "soon", "time": None, "title": "Bad"}]})
    got = runner.summarize(mail(), "Hi", server.ai)["events"]
    assert got == [{"date": "2026-12-20", "time": "7:00 PM", "title": "Band concert"}]


def test_old_summaries_are_redone_once_when_the_format_changes():
    store, calls = FakeStore(), []
    store.write("internal", "ingest_log", {"m1": {"status": "done", "attempts": 1, "hash": "h", "error": None}})
    ask = lambda m, t: calls.append(m.id) or GOOD
    summaries.save(store, [mail()], ask, NOW)
    summaries.save(store, [mail()], ask, NOW)
    assert calls == ["m1"]


def test_staff_search_includes_parentsquare_and_forwards():
    from sources import gmail
    q = gmail.personal_search(7, {"a": {"system": "d97"}}, ["pat@example.com"])
    assert "parentsquare.com" in q and "pat@example.com" in q and "-subject:" in q
    assert ")) OR from:parentsquare.com" in q  # Gmail reads "a -b OR c" as "a AND (-b OR c)"


def test_emails_still_to_do_include_older_versions():
    ledger = {"a": {"status": "done", "version": summaries.VERSION}, "b": {"status": "done"}, "c": {"status": "failed", "attempts": 1}}
    assert summaries.pending(ledger, ["a", "b", "c", "d"]) == ["b", "c", "d"]


@pytest.mark.parametrize("subject,text", [("IEP meeting", "Hi"), ("Hello", "A note from the counselor"), ("Update", "about the incident at lunch"), ("x", "your child's diagnosis")])
def test_private_topics_are_never_sent_to_google(server, subject, text):
    got = runner.summarize(mail(subject=subject), text, server.ai)
    assert not server.seen and got["student"] == "both" and "wasn’t sent" in got["summary"]


def test_a_retired_model_falls_back_to_the_next(server):
    server.codes[:] = [404]
    assert runner.summarize(mail(), "Hi", server.ai) == GOOD
    assert [r["model"] for r in server.seen] == list(runner.MODELS)


def test_the_free_limit_stops_without_using_up_an_emails_tries(server):
    server.codes[:] = [429]
    store = FakeStore()
    with pytest.raises(runner.ModelUnavailable, match="free limit"):
        summaries.save(store, [mail()], lambda m, t: runner.summarize(m, t, server.ai), NOW)
    assert not store.docs
