"""A pretend Gmail server, answering the way imaplib reports Gmail's replies."""

import imaplib
from datetime import UTC, datetime

import pytest

from sources import gmail

RAW = (
    b"From: =?utf-8?q?Jos=C3=A9_Roe?= <jroe@example.org>\r\nSubject: =?utf-8?b?w4lsw6h2ZQ==?=\r\nMIME-Version: 1.0\r\nContent-Type: multipart/alternative; boundary=b\r\n\r\n"
    b"--b\r\nContent-Type: text/plain; charset=utf-8\r\nContent-Transfer-Encoding: quoted-printable\r\n\r\nCaf=C3=A9\r\n--b\r\nContent-Type: text/html; charset=nonsense\r\n\r\n<p>Hi</p>\r\n--b--\r\n"
)
FACTS = b'3 (X-GM-THRID 255 X-GM-MSGID 4096 UID 7 INTERNALDATE "20-Dec-2026 18:30:00 -0600" BODY[] {9}'


class Imap:
    def __init__(self, ok=True):
        self.ok, self.calls = ok, []

    def login(self, user, password):
        self.password = password
        if not self.ok:
            raise imaplib.IMAP4.error("secret detail")

    def list(self):
        return "OK", [b'(\\HasNoChildren) "/" "INBOX"', b'(\\All \\HasNoChildren) "/" "[Gmail]/Alle Nachrichten"']

    def select(self, folder, readonly=False):
        self.folder, self.readonly = folder, readonly
        return "OK", [b"1"]

    def uid(self, command, *args):
        self.calls.append((command, *args))
        if command == "SEARCH":
            return "OK", [b"7"]
        if "BODY.PEEK[]" in args[1]:
            return "OK", [(FACTS, RAW), b")"]
        if "INTERNALDATE" in args[1]:
            return "OK", [b'3 (UID 7 INTERNALDATE "20-Dec-2026 18:30:00 -0600")']
        return "OK", [b"3 (X-GM-MSGID 4096 UID 7)"]


def test_reads_an_email_without_changing_the_mailbox():
    imap = Imap()
    box = gmail.Mailbox("a@example.com", "abcd efgh", lambda: imap)
    assert imap.password == "abcdefgh" and imap.readonly and imap.folder == '"[Gmail]/Alle Nachrichten"'
    assert box.search('from:x subject:("daily summary for")') == ["1000"]
    assert imap.calls[0] == ("SEARCH", "X-GM-RAW", '"from:x subject:(\\"daily summary for\\")"')
    mail = box.get("1000")
    assert (mail.id, mail.thread_id, mail.sender, mail.subject) == (
        "1000",
        "ff",
        "José Roe <jroe@example.org>",
        "Élève",
    )
    assert mail.text.strip() == "Café" and "<p>Hi</p>" in mail.html
    assert mail.received_ms == int(datetime(2026, 12, 21, 0, 30, tzinfo=UTC).timestamp() * 1000)


def test_a_reply_only_counts_if_it_came_later():
    box = gmail.Mailbox("a@example.com", "p", Imap)
    assert box.replied("ff", datetime(2026, 12, 20, tzinfo=UTC)) and not box.replied(
        "ff", datetime(2026, 12, 22, tzinfo=UTC)
    )


def test_a_wrong_password_is_explained_without_details():
    with pytest.raises(gmail.GmailRejected) as problem:
        gmail.Mailbox("a@example.com", "p", lambda: Imap(ok=False))
    assert "secret detail" not in str(problem.value)


def test_daily_sync_asks_only_for_report_senders():
    both = {"a": {"system": "d97"}, "b": {"system": "oprfhs"}}
    assert (
        gmail.query(7, gmail.report_senders(both))
        == "newer_than:7d from:(no-reply@rackspace.powerschool.com OR do.not.reply@oprfhs.org)"
    )
    assert "oprfhs" not in gmail.query(7, gmail.report_senders({"a": {"system": "d97"}}))


def test_staff_search_only_covers_the_familys_schools():
    search = gmail.personal_search(7, {"a": {"system": "d97"}})
    assert "from:(op97.org)" in search and "oprfhs" not in search


def test_canvas_messages_are_read_only_where_the_school_uses_canvas():
    assert "from:instructure.com" in gmail.personal_search(7, {"a": {"system": "d97"}})
    assert "instructure" not in gmail.personal_search(7, {"a": {"system": "oprfhs"}})
    assert (
        "instructure.com"
        in gmail.personal_search(7, {"a": {"system": "d97"}}, ["pat@example.com"]).split("pat@example.com")[1]
    )
