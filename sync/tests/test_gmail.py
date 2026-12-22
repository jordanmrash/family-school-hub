import json
import time

from googleapiclient.discovery import build_from_document
from googleapiclient.http import HttpMockSequence
from sources import gmail

DOC = {"name": "gmail", "version": "v1", "rootUrl": "https://example.test/", "servicePath": "", "baseUrl": "https://example.test/",
       "batchPath": "b", "schemas": {"R": {"id": "R", "type": "object"}}, "resources": {"users": {"resources": {"messages": {"methods": {"list": {
           "id": "l", "path": "m/{userId}", "httpMethod": "GET", "response": {"$ref": "R"}, "parameters": {
               "userId": {"type": "string", "location": "path", "required": True},
               **{n: {"type": "string", "location": "query"} for n in ("q", "pageToken", "maxResults")}}}}}}}}}
LIMITED = json.dumps({"error": {"code": 403, "message": "Quota", "errors": [{"reason": "rateLimitExceeded"}]}})


def test_waits_and_retries_when_google_limits_us(monkeypatch):
    monkeypatch.setattr(time, "sleep", lambda s: None)
    http = HttpMockSequence([({"status": "403", "content-type": "application/json"}, LIMITED),
                             ({"status": "200"}, json.dumps({"messages": [{"id": "a"}]}))])
    assert gmail.list_ids(build_from_document(DOC, http=http), 7, ["x.example"]) == ["a"]


def test_daily_sync_asks_only_for_report_senders():
    both = {"a": {"system": "d97"}, "b": {"system": "oprfhs"}}
    assert gmail.query(7, gmail.report_senders(both)) == "newer_than:7d from:(no-reply@rackspace.powerschool.com OR do.not.reply@oprfhs.org)"
    assert "oprfhs" not in gmail.query(7, gmail.report_senders({"a": {"system": "d97"}}))


def test_staff_search_only_covers_the_familys_schools():
    search = gmail.personal_search(7, {"a": {"system": "d97"}})
    assert "from:(op97.org)" in search and "oprfhs" not in search
