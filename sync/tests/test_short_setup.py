"""The app's side of the shorter setup: built-in AI by default, clear Gmail mistakes, and the school email checklist."""

import json

import pytest

import household
import server
from llm import builtin, runner
from tests.test_server import FAMILY, SMALL, site  # noqa: F401 (a fixture)


def setup(site):
    return json.loads(site.call("/api/setup")[1])


def test_setup_says_whether_this_copy_has_the_built_in_ai(site, monkeypatch):  # noqa: F811
    monkeypatch.setattr(builtin, "check", lambda: None)
    assert setup(site)["builtin"] is True

    def missing():
        raise runner.ModelUnavailable("The built-in AI is missing or damaged. Please install the app again.")

    monkeypatch.setattr(builtin, "check", missing)
    assert setup(site)["builtin"] is False


def test_the_built_in_ai_cannot_be_chosen_if_this_copy_has_none(site, monkeypatch):  # noqa: F811
    site.saved["gmail"] = "p"
    chosen = SMALL | {"summaries": True, "summarizer": "builtin"}

    def missing():
        raise runner.ModelUnavailable("The built-in AI is missing or damaged. Please install the app again.")

    monkeypatch.setattr(builtin, "check", missing)
    code, reply = site.call("/api/finish", {"settings": chosen})
    assert code == 400 and "install the app again" in reply and not household.PATH.exists()
    monkeypatch.setattr(builtin, "check", lambda: None)
    assert site.call("/api/finish", {"settings": chosen})[0] == 200


@pytest.mark.parametrize(
    "typed",
    ["MyNormal-Password1", "abcd efgh ijkl mno", "abcd efgh ijkl mnop q", "abcdefghijklmno1", "correct horse battery"],
)
def test_a_normal_password_is_caught_and_never_sent_to_google(site, monkeypatch, typed):  # noqa: F811
    monkeypatch.setattr(server.gmail, "Mailbox", lambda *a: pytest.fail("sent to Google"))
    code, reply = site.call("/api/connect", {"kind": "gmail", "address": "pat@example.com", "password": typed})
    assert code == 400 and "16 letters" in reply and typed not in reply and not site.saved


@pytest.mark.parametrize(
    "typed", ["abcd efgh ijkl mnop", "abcdefghijklmnop", " ABCD EFGH IJKL MNOP ", "abcd\u00a0efgh\u00a0ijkl\u00a0mnop"]
)
def test_an_app_password_works_however_it_was_pasted(site, monkeypatch, typed):  # noqa: F811
    tried = []

    class Mailbox:
        def __init__(self, address, password):
            tried.append(password)

        def close(self):
            pass

    monkeypatch.setattr(server.gmail, "Mailbox", Mailbox)
    assert site.call("/api/connect", {"kind": "gmail", "address": "pat@example.com", "password": typed})[0] == 200
    assert tried == [site.saved["gmail"]] and tried[0].lower() == "abcdefghijklmnop"


def test_a_refused_app_password_says_what_to_check(site, monkeypatch):  # noqa: F811
    def refused(*args):
        raise server.gmail.GmailRejected("Gmail did not accept this address and app password")

    monkeypatch.setattr(server.gmail, "Mailbox", refused)
    code, reply = site.call(
        "/api/connect", {"kind": "gmail", "address": "pat@example.com", "password": "abcdefghijklmnop"}
    )
    assert code == 400 and "same Google Account" in reply and not site.saved


def test_the_school_email_checklist_is_remembered(site):  # noqa: F811
    site.saved["gmail"] = "p"
    site.call("/api/finish", {"settings": SMALL})
    first = json.loads(site.call("/api/data")[1])["checklist"]
    assert (
        [g["id"] for g in first["guides"]] == ["powerschool", "canvas", "parentsquare"]
        and first["done"] == []
        and first["hidden"] is False
    )
    assert site.call("/api/checklist", {"done": ["canvas"], "hidden": False})[0] == 200
    assert json.loads(site.call("/api/data")[1])["checklist"]["done"] == ["canvas"]
    assert site.call("/api/checklist", {"done": ["canvas"], "hidden": True})[0] == 200
    assert json.loads(site.call("/api/data")[1])["checklist"]["hidden"] is True
    assert len(site.updates) == 1  # ticking a box doesn't start an update


@pytest.mark.parametrize(
    "wrong",
    [
        {},
        {"done": "canvas", "hidden": False},
        {"done": ["nonsense"], "hidden": False},
        {"done": [5], "hidden": False},
        {"done": [], "hidden": "yes"},
    ],
)
def test_a_strange_checklist_changes_nothing(site, wrong):  # noqa: F811
    site.saved["gmail"] = "p"
    site.call("/api/finish", {"settings": SMALL})
    before = household.PATH.read_text(encoding="utf-8")
    assert site.call("/api/checklist", wrong)[0] == 400 and household.PATH.read_text(encoding="utf-8") == before


def test_saving_settings_again_keeps_the_checklist_and_update_choice(site):  # noqa: F811
    """The page sends only what it shows, so the app itself must keep the rest."""
    site.saved["gmail"] = "p"
    site.call("/api/finish", {"settings": SMALL})
    site.call("/api/updates", {"updates": "daily"})
    site.call("/api/checklist", {"done": ["parentsquare"], "hidden": True})
    assert site.call("/api/finish", {"settings": SMALL})[0] == 200
    data = json.loads(site.call("/api/data")[1])
    assert (
        data["updates"] == "daily"
        and data["checklist"]["done"] == ["parentsquare"]
        and data["checklist"]["hidden"] is True
    )
    assert site.call("/api/finish", {"settings": SMALL | {"updates": "often"}})[0] == 200
    assert json.loads(site.call("/api/data")[1])["updates"] == "often"
