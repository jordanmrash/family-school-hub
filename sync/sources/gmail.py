"""Read-only Gmail over IMAP, with an app password the family can turn off at any time.

The mailbox is opened read-only: nothing is ever marked read, moved, sent or deleted.
"""

import email
import email.policy
import imaplib
import re
import time
from dataclasses import dataclass

import keychain
from schools import SYSTEMS

HOST = "imap.gmail.com"
BATCH = 200


class GmailError(RuntimeError):
    pass


class GmailRejected(GmailError):
    """Gmail refused the address or app password."""


@dataclass
class Email:
    id: str
    sender: str
    subject: str
    received_ms: int
    text: str
    html: str
    thread_id: str = ""


def _hex(number) -> str:
    return format(int(number), "x")  # the form Gmail uses in web addresses


def parse(raw: bytes, facts: str) -> Email:
    message = email.message_from_bytes(raw, policy=email.policy.default)
    bodies = {"text/plain": "", "text/html": ""}
    for part in message.walk():
        if part.get_content_type() in bodies and not part.get_filename():
            data = part.get_payload(decode=True) or b""
            try:
                bodies[part.get_content_type()] += data.decode(part.get_content_charset() or "utf-8", "replace")
            except LookupError:
                bodies[part.get_content_type()] += data.decode("utf-8", "replace")
    when = imaplib.Internaldate2tuple(facts.encode())
    return Email(
        _hex(re.search(r"X-GM-MSGID (\d+)", facts)[1]),
        str(message.get("From", "")),
        str(message.get("Subject", "")),
        int(time.mktime(when) * 1000),
        bodies["text/plain"],
        bodies["text/html"],
        _hex(re.search(r"X-GM-THRID (\d+)", facts)[1]),
    )


class Mailbox:
    def __init__(self, address: str, password: str, connect=None):
        self.uids: dict[str, str] = {}
        try:
            self.imap = (connect or (lambda: imaplib.IMAP4_SSL(HOST, timeout=60)))()
        except OSError:
            raise GmailError("Gmail could not be reached") from None
        try:
            self.imap.login(address, password.replace(" ", ""))
        except imaplib.IMAP4.error:
            raise GmailRejected("Gmail did not accept this address and app password") from None
        self._ok(self.imap.select(f'"{self._all_mail()}"', readonly=True))

    def _ok(self, answer):
        if answer[0] != "OK":
            raise GmailError("Gmail did not answer as expected")
        return answer[1]

    def _all_mail(self) -> str:
        for line in self._ok(self.imap.list()):  # the folder's name depends on the account's language
            if isinstance(line, bytes) and b"\\All" in line:
                return line.decode().rsplit('"', 2)[1]
        raise GmailError("Turn on “Show in IMAP” for All Mail in Gmail’s label settings")

    def close(self) -> None:
        try:
            self.imap.logout()
        except (OSError, imaplib.IMAP4.error):
            pass

    def search(self, words: str) -> list[str]:
        quoted = '"' + words.replace("\\", "\\\\").replace('"', '\\"') + '"'
        uids, ids = (self._ok(self.imap.uid("SEARCH", "X-GM-RAW", quoted))[0] or b"").decode().split(), []
        for start in range(0, len(uids), BATCH):
            for line in self._ok(self.imap.uid("FETCH", ",".join(uids[start : start + BATCH]), "(UID X-GM-MSGID)")):
                found = line.decode() if isinstance(line, bytes) else ""
                number, uid = re.search(r"X-GM-MSGID (\d+)", found), re.search(r"\bUID (\d+)", found)
                if number and uid:
                    self.uids[_hex(number[1])] = uid[1]
                    ids.append(_hex(number[1]))
        return ids

    def get(self, message_id: str) -> Email:
        parts = self._ok(
            self.imap.uid("FETCH", self.uids[message_id], "(X-GM-MSGID X-GM-THRID INTERNALDATE BODY.PEEK[])")
        )
        pair = next((p for p in parts if isinstance(p, tuple)), None)
        if not pair:
            raise GmailError("Gmail did not return an email")
        return parse(pair[1], pair[0].decode() + " " + " ".join(p.decode() for p in parts if isinstance(p, bytes)))

    def replied(self, thread_id: str, after) -> bool:
        uids = (
            (
                self._ok(self.imap.uid("SEARCH", "X-GM-THRID", str(int(thread_id, 16)), "X-GM-RAW", '"in:sent"'))[0]
                or b""
            )
            .decode()
            .split()
        )
        if not uids:
            return False
        dates = [
            imaplib.Internaldate2tuple(l)
            for l in self._ok(self.imap.uid("FETCH", ",".join(uids), "(INTERNALDATE)"))
            if isinstance(l, bytes)
        ]
        return any(d and time.mktime(d) > after.timestamp() for d in dates)


def service(config: dict) -> Mailbox:
    return Mailbox(config["gmail"], keychain.load("gmail"))


def query(days: int, senders: list[str]) -> str:
    return f"newer_than:{days}d from:({' OR '.join(senders)})"


def _systems(students: dict) -> list[dict]:
    used = {p["system"] for p in students.values()}
    return [SYSTEMS[k] for k in sorted(used)]


def report_senders(students: dict) -> list[str]:
    return [s["reports"] for s in _systems(students)]


def personal_search(days: int, students: dict, forwarders: list[str] = ()) -> str:
    """Staff mail, ParentSquare messages, and school mail a trusted parent forwarded.

    Leaves out automatic messages, which are handled elsewhere or not worth a summary.
    """
    systems = _systems(students)
    domains, automatic = (
        " OR ".join(s["domain"] for s in systems),
        " OR ".join(a for s in systems for a in s["automatic"]),
    )
    messages = [s["messages"] for s in systems if "messages" in s]  # teachers' messages sent through Canvas
    mine = f"((from:({domains}) -from:({automatic})) OR from:parentsquare.com{''.join(f' OR from:{m}' for m in messages)})"  # Gmail reads "a -b OR c" as "a AND (-b OR c)"
    forwarded = [
        f"(from:{f} subject:(Fwd OR FW) ({' OR '.join([domains, 'parentsquare.com', *messages])}))" for f in forwarders
    ]
    return (
        f'newer_than:{days}d ({" OR ".join([mine, *forwarded])}) -subject:("daily summary for" OR "weekly summary for")'
    )


def classroom_search(days: int, forwarders: list[str]) -> str:
    senders = " OR ".join(["no-reply@classroom.google.com", *forwarders])
    return f'newer_than:{days}d from:({senders}) subject:("daily summary for" OR "weekly summary for")'
