"""Summaries of personally written school email, stored where only parents can read them."""

import hashlib
from datetime import datetime, timedelta
from email.utils import parseaddr

from llm.runner import BadReply
from parsers.text import clean
from runstate import CHICAGO

MAX_ATTEMPTS = 3
VERSION = 2  # 2: dates for the calendar. Older summaries are redone once.
REPLY_DAYS = 30
FALLBACK = {
    "student": "both",
    "summary": "This email couldn’t be summarized. Please open it in Gmail.",
    "action": None,
    "due": None,
    "events": [],
}


def _current(entry: dict) -> bool:
    return entry.get("status") == "done" and entry.get("version") == VERSION


def pending(ledger: dict, ids: list[str]) -> list[str]:
    """Emails not yet summarized in the current format."""
    return [i for i in ids if not _current(ledger.get(i, {}))]


def save(store, emails, ask, now, mailbox="") -> None:
    """ask(mail, text) → checked summary. Ledger entries follow the data they describe."""
    ledger = store.collection("internal", "ingest_log")
    current = _current
    seen = {e["hash"] for e in ledger.values() if current(e)}
    for mail in sorted(emails, key=lambda m: m.received_ms):
        entry = ledger.get(mail.id, {"attempts": 0})
        if current(entry):
            continue
        if entry.get("status") == "done":
            entry = {"attempts": 0}  # an older version: redo it
        text = clean(mail.text, mail.html)
        digest = hashlib.sha256(f"{mail.sender}|{mail.subject}|{text}".encode()).hexdigest()
        attempts = entry["attempts"] + 1
        if text and digest not in seen:
            try:
                reply = ask(mail, text)
            except BadReply as error:
                if attempts < MAX_ATTEMPTS:
                    store.write(
                        "internal",
                        "ingest_log",
                        {mail.id: {"status": "failed", "attempts": attempts, "hash": digest, "error": str(error)}},
                    )
                    continue
                reply = FALLBACK
            received = datetime.fromtimestamp(mail.received_ms / 1000, CHICAGO)
            name, address = parseaddr(mail.sender)
            store.write(
                "parents",
                "messages",
                {
                    mail.id: reply
                    | {
                        "from": name or address,
                        "subject": mail.subject[:200],
                        "received": received.isoformat(),
                        "threadId": mail.thread_id,
                        "mailbox": mailbox,
                        "replied": False,
                    }
                },
            )
        seen.add(digest)
        store.write(
            "internal",
            "ingest_log",
            {mail.id: {"status": "done", "attempts": attempts, "hash": digest, "error": None, "version": VERSION}},
        )


def mark_replies(store, replied, now) -> None:
    """replied(thread_id, after) → whether this mailbox answered later in the thread."""
    cutoff = now - timedelta(days=REPLY_DAYS)
    for key, message in store.collection("parents", "messages").items():
        received = datetime.fromisoformat(message["received"])
        if (
            message["action"]
            and not message["replied"]
            and received >= cutoff
            and replied(message["threadId"], received)
        ):
            store.write("parents", "messages", {key: message | {"replied": True}})
