"""Read-only Gmail fetch of school emails, selected by sender (no label or filters needed)."""
import base64
import json
from dataclasses import asdict, dataclass

import keychain
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from schools import SYSTEMS

RETRIES = 7  # growing waits, long enough to outlast Google's per-minute limit


@dataclass
class Email:
    id: str
    sender: str
    subject: str
    received_ms: int
    text: str
    html: str
    thread_id: str = ""


def service():
    creds = Credentials.from_authorized_user_info(json.loads(keychain.load("gmail-token")))
    return build("gmail", "v1", credentials=creds, cache_discovery=False)


def _bodies(part, out):
    data = part.get("body", {}).get("data")
    kind = part.get("mimeType")
    if data and kind in ("text/plain", "text/html") and not part.get("filename"):
        out[kind] = out.get(kind, "") + base64.urlsafe_b64decode(data).decode("utf-8", "replace")
    for child in part.get("parts", []):
        _bodies(child, out)


def query(days: int, senders: list[str]) -> str:
    return f"newer_than:{days}d from:({' OR '.join(senders)})"


def list_ids(api, days: int, senders: list[str] = (), search: str | None = None) -> list[str]:
    ids, token = [], None
    while True:
        page = api.users().messages().list(userId="me", q=search or query(days, senders), pageToken=token,
                                           maxResults=500).execute(num_retries=RETRIES)
        ids += [m["id"] for m in page.get("messages", [])]
        token = page.get("nextPageToken")
        if not token:
            return ids


def get(api, message_id: str) -> Email:
    raw = api.users().messages().get(userId="me", id=message_id, format="full").execute(num_retries=RETRIES)
    headers = {h["name"].lower(): h["value"] for h in raw["payload"]["headers"]}
    bodies = {}
    _bodies(raw["payload"], bodies)
    return Email(raw["id"], headers.get("from", ""), headers.get("subject", ""),
                 int(raw["internalDate"]), bodies.get("text/plain", ""), bodies.get("text/html", ""), raw.get("threadId", ""))


def to_dict(email: Email) -> dict:
    return asdict(email)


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
    domains, automatic = " OR ".join(s["domain"] for s in systems), " OR ".join(a for s in systems for a in s["automatic"])
    mine = f"((from:({domains}) -from:({automatic})) OR from:parentsquare.com)"  # Gmail reads "a -b OR c" as "a AND (-b OR c)"
    forwarded = [f"(from:{f} subject:(Fwd OR FW) ({domains} OR parentsquare.com))" for f in forwarders]
    return f'newer_than:{days}d ({" OR ".join([mine, *forwarded])}) -subject:("daily summary for" OR "weekly summary for")'


def replied(api, thread_id: str, after) -> bool:
    thread = api.users().threads().get(userId="me", id=thread_id, format="minimal").execute(num_retries=RETRIES)
    return any("SENT" in m.get("labelIds", []) and int(m["internalDate"]) / 1000 > after.timestamp() for m in thread["messages"])


def classroom_search(days: int, forwarders: list[str]) -> str:
    senders = " OR ".join(["no-reply@classroom.google.com", *forwarders])
    return f'newer_than:{days}d from:({senders}) subject:("daily summary for" OR "weekly summary for")'
