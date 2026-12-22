"""A family's own AI, with a pretend server on this computer."""
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

import household
import main
import server as app
import summaries
from llm import runner
from tests.test_household import FAMILY
from tests.test_pipeline import FakeStore
from tests.test_server import SMALL, site  # noqa: F401
from tests.test_summaries import GOOD, NOW, mail

KIDS = {"ava": {}, "ben": {}}


@pytest.fixture
def own():
    class Model(BaseHTTPRequestHandler):
        reply, seen, codes, models, keys, moved = json.dumps(GOOD), [], [], ["small"], [], None

        def _send(self, code, body):
            self.send_response(code)
            if Model.moved:
                self.send_header("Location", Model.moved)
            self.end_headers()
            self.wfile.write(json.dumps(body).encode())

        def do_GET(self):
            self._send(200, {"data": [m if isinstance(m, dict) else {"id": m} for m in Model.models]}) if self.path == "/v1/models" else self._send(404, {})

        def do_POST(self):
            Model.seen.append(json.loads(self.rfile.read(int(self.headers["Content-Length"]))) | {"path": self.path})
            Model.keys.append(self.headers.get("Authorization"))
            self._send(Model.codes.pop(0) if Model.codes else 200, {"choices": [{"message": {"content": Model.reply}}]})

        def log_message(self, *a):
            pass
    httpd = HTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=httpd.serve_forever, args=(0.02,), daemon=True).start()
    Model.address = f"http://127.0.0.1:{httpd.server_port}/v1"
    Model.ai = runner.Ai("", "p", runner.schema(KIDS), Model.address, 0, ("small",), True)
    yield Model
    httpd.shutdown()
    httpd.server_close()


def test_own_ai_summarizes_and_works_without_a_key(own):
    assert runner.summarize(mail(), "Hi", own.ai) == GOOD
    assert own.seen[0]["model"] == "small" and own.seen[0]["path"] == "/v1/chat/completions" and "tools" not in own.seen[0]
    assert own.keys == [None]


def test_private_topics_can_be_summarized_because_nothing_leaves_home(own):
    assert runner.summarize(mail(subject="IEP meeting"), "Hi", own.ai) == GOOD


def test_servers_that_refuse_the_extra_settings_still_work(own):
    own.codes[:] = [400, 400]
    assert runner.summarize(mail(), "Hi", own.ai) == GOOD
    assert "response_format" in own.seen[1] and "response_format" not in own.seen[2] and "chat_template_kwargs" not in own.seen[1]


@pytest.mark.parametrize("wrap", ["<think>Hmm {maybe}</think>\n%s", "```json\n%s\n```", "Here it is:\n%s\nDone."])
def test_json_is_found_inside_chatty_replies(own, wrap):
    own.reply = wrap % json.dumps(GOOD)
    assert runner.summarize(mail(), "Hi", own.ai) == GOOD


def test_addresses_are_tidied():
    for typed in ("http://localhost:11434", "http://localhost:11434/", "http://localhost:11434/v1/", "localhost:11434", "http://localhost:11434/v1/chat/completions"):
        assert runner.own_address(typed) == "http://localhost:11434/v1"


@pytest.mark.parametrize("ip,fine", [("127.0.0.1", True), ("192.168.1.20", True), ("10.0.0.4", True), ("100.101.1.2", True), ("::1", True), ("8.8.8.8", False), ("100.200.1.2", False)])
def test_only_addresses_at_home_are_accepted(monkeypatch, ip, fine):
    monkeypatch.setattr(runner.socket, "getaddrinfo", lambda *a, **k: [(0, 0, 0, "", (ip, 0))])
    if fine:
        assert runner.own_address("http://box.example:8000") == "http://box.example:8000/v1"
    else:
        with pytest.raises(runner.ModelUnavailable, match="own network"):
            runner.own_address("https://box.example")


@pytest.mark.parametrize("bad", ["ftp://localhost", "http://", "http://user:pw@localhost:1", "http://localhost:abc", "http://localhost/v1?x=1"])
def test_odd_addresses_are_refused(bad):
    with pytest.raises(runner.ModelUnavailable, match="address"):
        runner.own_address(bad)


def test_an_email_is_never_forwarded_to_another_address(own):
    own.moved, own.codes[:] = "http://127.0.0.1:9/v1", [302]
    with pytest.raises(runner.ModelUnavailable):
        runner.summarize(mail(), "Hi", own.ai)
    assert len(own.seen) == 1


def test_a_blank_model_uses_the_only_one_or_asks(own):
    own.reply = json.dumps(GOOD | {"student": "both"})
    assert runner.check_own(own.address, "", "")["model"] == "small"
    own.models = ["one", "two"]
    with pytest.raises(runner.ModelUnavailable, match="one, two"):
        runner.check_own(own.address, "", "")


CLOUD = [{"id": "fireworks.kimi", "recipe": "cloud"}, {"id": "gpt-x", "owned_by": "remote"}, {"id": "glm:cloud"}, {"id": "gpt-oss:120b-cloud"}]


@pytest.mark.parametrize("entry", CLOUD, ids=lambda e: e["id"])
def test_a_model_that_runs_at_a_company_is_refused_before_anything_is_sent(own, entry):
    own.models, own.reply = ["small", entry], json.dumps(GOOD | {"student": "both"})
    with pytest.raises(runner.ModelUnavailable, match="another company"):
        runner.check_own(own.address, entry["id"], "")
    assert own.seen == [] and runner.check_own(own.address, "", "")["model"] == "small"


def test_a_wrong_model_name_lists_the_real_ones(own):
    own.codes[:] = [404]
    with pytest.raises(runner.ModelUnavailable, match="small"):
        runner.check_own(own.address, "typo", "")


def test_the_check_sends_no_family_information_and_needs_usable_json(own):
    own.reply = json.dumps(GOOD | {"student": "both"})
    runner.check_own(own.address, "small", "k")
    assert "Ava" not in json.dumps(own.seen) and own.keys == ["Bearer k"]
    own.reply = "I am a poem"
    with pytest.raises(runner.ModelUnavailable, match="different model"):
        runner.check_own(own.address, "small", "")


def test_a_stopped_server_gives_a_clear_message():
    ai = runner.Ai("", "p", runner.schema(KIDS), "http://127.0.0.1:9/v1", 0, ("small",), True)
    with pytest.raises(runner.ModelUnavailable, match="running"):
        runner.summarize(mail(), "Hi", ai)


def test_a_slow_ai_stops_in_time_and_keeps_what_it_finished(own):
    store = FakeStore()
    own.ai.stop = time.monotonic() + 60

    def ask(m, t):
        reply = runner.summarize(m, t, own.ai)
        own.ai.stop = 0
        return reply
    with pytest.raises(runner.ModelUnavailable, match="next"):
        summaries.save(store, [mail("a"), mail("b", "Another email")], ask, NOW)
    assert len(store.collection("parents", "messages")) == 1 and "b" not in store.collection("internal", "ingest_log")
    assert runner.OWN_BUDGET + 2 * runner.OWN_TIMEOUT < main.TIME_LIMIT


def test_the_familys_choice_is_used(own, monkeypatch):
    saved = {"gemini": "g", "own-ai": json.dumps({"address": own.address, "model": "small", "key": ""})}
    monkeypatch.setattr(runner.keychain, "load", saved.__getitem__)
    for choice, is_own in ((None, False), ("gemini", False), ("own", True)):
        students, config = household.build(FAMILY | ({"summarizer": choice} if choice else {}))
        assert runner.ai(config, students).own is is_own
    with pytest.raises(household.SetupError):
        household.build(FAMILY | {"summarizer": "other"})


def test_setup_connects_own_ai_and_deletes_the_gemini_key(site, own):  # noqa: F811
    own.reply = json.dumps(GOOD | {"student": "both"})
    code, text = site.call("/api/connect", {"kind": "own-ai", "address": own.address, "model": "", "key": ""})
    assert code == 200 and json.loads(site.saved["own-ai"]) == {"address": own.address, "model": "small", "key": ""}
    assert "own-ai" in json.loads(site.call("/api/setup")[1])["saved"]
    site.saved |= {"gmail": "p", "gemini": "g"}
    assert site.call("/api/finish", {"settings": SMALL | {"summaries": True, "summarizer": "own"}})[0] == 200
    assert "gemini" not in site.saved and "own-ai" in site.saved
    assert site.call("/api/finish", {"settings": SMALL})[0] == 200
    assert "own-ai" not in site.saved


def test_setup_says_when_own_ai_is_still_missing(site):  # noqa: F811
    site.saved |= {"gmail": "p", "gemini": "g"}
    code, text = site.call("/api/finish", {"settings": SMALL | {"summaries": True, "summarizer": "own"}})
    assert code == 400 and "Your own AI" in json.loads(text)["error"]
