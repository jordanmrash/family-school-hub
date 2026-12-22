"""The setup page's server, with pretend outside services."""
import json
import threading
import urllib.error
import urllib.request

import pytest

import household
import server
from store.local import Local
from tests.test_household import FAMILY
from tests.test_pipeline import FakeStore

SMALL = FAMILY | {"summaries": False, "students": FAMILY["students"][1:]}


@pytest.fixture
def site(tmp_path, monkeypatch):
    secrets = {}
    monkeypatch.setattr(server.appdir, "HOME", tmp_path)
    monkeypatch.setattr(household, "PATH", tmp_path / "family.json")
    monkeypatch.setattr(household.load, "__defaults__", (tmp_path / "family.json",))
    monkeypatch.setattr(household.save, "__defaults__", (tmp_path / "family.json",))
    monkeypatch.setattr(Local.__init__, "__defaults__", (tmp_path / "data",))
    for name, fake in (("store", secrets.__setitem__), ("has", secrets.__contains__), ("delete", lambda n: secrets.pop(n, None))):
        monkeypatch.setattr(server.keychain, name, fake)
    monkeypatch.setattr(server.updater, "start", lambda *a: site.updates.append(a))
    monkeypatch.setattr(server.autostart, "forget", lambda: None)
    monkeypatch.setattr(server.autostart, "stop", lambda: None)
    (tmp_path / "web").mkdir()
    (tmp_path / "web" / "index.html").write_text("page")
    monkeypatch.setattr(server.Handler, "web", tmp_path / "web")
    httpd = server.make(0)
    threading.Thread(target=httpd.serve_forever, args=(0.02,), daemon=True).start()

    class site:
        base, updates, saved, home = f"http://127.0.0.1:{httpd.server_port}", [], secrets, tmp_path

        @staticmethod
        def call(path, body=None, **headers):
            headers = {"Origin": site.base, "Content-Type": "application/json"} | {k.replace("_", "-"): v for k, v in headers.items()} if body is not None else {k.replace("_", "-"): v for k, v in headers.items()}
            request = urllib.request.Request(site.base + path, None if body is None else json.dumps(body).encode(), {k: v for k, v in headers.items() if v})
            try:
                with urllib.request.urlopen(request) as reply:
                    return reply.status, reply.read().decode()
            except urllib.error.HTTPError as error:
                return error.code, error.read().decode()
    yield site
    httpd.shutdown()
    httpd.server_close()


def test_other_websites_cannot_read_or_change_anything(site):
    evil = "https://evil.example"
    assert site.call("/api/setup")[0] == 200
    for headers in ({"Origin": evil}, {"Host": "evil.example"}, {"Sec_Fetch_Site": "cross-site"}):
        assert site.call("/api/setup", **headers)[0] == 403
        assert site.call("/api/update", {}, **headers)[0] == 403
    assert site.call("/api/update", {}, Content_Type="text/plain")[0] == 403 and site.call("/api/update", {}, Origin=None)[0] == 403
    assert not site.updates


def test_files_outside_the_website_are_not_served(site):
    household.save(SMALL, site.home / "family.json")
    assert site.call("/")[1] == "page"
    assert site.call("/../family.json")[0] == 404 and site.call("/%2e%2e/family.json")[0] == 404 and site.call("//etc/passwd")[0] == 404


def test_a_password_is_saved_only_if_it_works_and_never_shown(site, monkeypatch):
    class Box:
        def __init__(self, address, password):
            if password != "goodpassword":
                raise server.gmail.GmailRejected("Gmail did not accept this address and app password")

        def close(self):
            pass
    monkeypatch.setattr(server.gmail, "Mailbox", Box)
    code, text = site.call("/api/connect", {"kind": "gmail", "address": "a@example.com", "password": "wrong"})
    assert code == 400 and "did not accept" in text and not site.saved
    assert site.call("/api/connect", {"kind": "gmail", "address": "a@example.com", "password": "good password"})[0] == 200
    assert site.saved == {"gmail": "goodpassword"}
    state = site.call("/api/setup")[1]
    assert json.loads(state)["saved"] == ["gmail"] and "goodpassword" not in state


def test_gemini_needs_agreement(site, monkeypatch):
    monkeypatch.setattr(server.runner, "check_key", lambda key: None)
    assert site.call("/api/connect", {"kind": "gemini", "key": "k"})[0] == 400 and not site.saved
    assert site.call("/api/connect", {"kind": "gemini", "key": "k", "agreed": True})[0] == 200


def test_skyward_sign_in_is_saved_for_the_right_kid(site, monkeypatch):
    seen = []
    monkeypatch.setattr(server.skyward, "check", lambda cred, name: seen.append(name))
    body = {"kind": "skyward", "username": "u", "password": "p", "settings": FAMILY}
    assert site.call("/api/connect", body | {"student": "ben"})[0] == 400  # not a Skyward school
    assert site.call("/api/connect", body | {"student": "ava"})[0] == 200
    assert seen == ["Avery"] and list(site.saved) == ["skyward-ava"]


def test_setup_finishes_only_when_everything_chosen_is_connected(site):
    code, text = site.call("/api/finish", {"settings": FAMILY})
    assert code == 400 and "Gmail" in text and "Gemini" in text and "Ava’s Skyward" in json.loads(text)["error"]
    site.saved["gmail"] = "p"
    assert site.call("/api/finish", {"settings": SMALL})[0] == 200
    assert site.updates and json.loads(site.call("/api/setup")[1])["settings"]["students"][0]["nickname"] == "Ben"


def test_turning_gemini_off_deletes_its_key_and_hides_old_summaries(site):
    site.saved |= {"gmail": "p", "gemini": "k"}
    Local().write("parents", "messages", {"m": {"summary": "old"}})
    site.call("/api/finish", {"settings": SMALL})
    assert "gemini" not in site.saved and json.loads(site.call("/api/data")[1])["mail"]["messages"] == []


def test_instructions_match_the_familys_schools(site):
    ids = lambda s: [g["id"] for g in json.loads(site.call("/api/guide", {"settings": s})[1])["guides"]]
    assert ids(SMALL) == ["powerschool", "parentsquare"]
    assert ids(FAMILY) == ["powerschool", "skyward_mail", "classroom", "parentsquare"]
    assert "pat.doe@example.com" in site.call("/api/guide", {"settings": SMALL})[1]


def test_removing_deletes_passwords_settings_and_data(site):
    site.saved["gmail"] = "p"
    site.call("/api/finish", {"settings": SMALL})
    Local().write("ben", "meta", {"x": {}})
    assert site.call("/api/remove", {})[0] == 400 and site.saved
    assert site.call("/api/remove", {"confirm": "remove"})[0] == 200
    assert not site.saved and [p.name for p in site.home.iterdir()] == ["web"]


def test_unexpected_problems_do_not_reveal_details(site, monkeypatch):
    monkeypatch.setattr(server.gmail, "Mailbox", lambda *a: 1 / 0)
    code, text = site.call("/api/connect", {"kind": "gmail", "address": "a@example.com", "password": "p"})
    assert code == 500 and "zero" not in text


def test_local_files_behave_like_the_test_store(tmp_path):
    real, fake = Local(tmp_path), FakeStore()
    for store in (real, fake):
        store.write("ben", "meta", {"a": {"n": 1}, "b": {"n": 2}})
        store.write("ben", "meta", {"a": {"é": None}})
    assert real.collection("ben", "meta") == fake.collection("ben", "meta") and real.get("ben", "meta", "zz") is None
    for owner in ("../x", "", "a/b"):
        with pytest.raises(ValueError):
            real.write(owner, "meta", {})


def test_a_removed_kids_skyward_password_is_deleted(site):
    site.saved |= {"gmail": "p", "gemini": "k", "skyward-ava": "s"}
    assert site.call("/api/finish", {"settings": FAMILY})[0] == 200
    assert "skyward-ava" in site.saved
    assert site.call("/api/finish", {"settings": SMALL})[0] == 200
    assert list(site.saved) == ["gmail"]
