"""Decide what each email is, from its real sender address and subject.

Mail written by a person defaults to parents_only: it can hold IEP, counseling or
incident details, so it must never reach a page the kids can see automatically.
"""

from email.utils import parseaddr

from schools import SYSTEMS

_SCHOOL_DOMAINS = {s["domain"] for s in SYSTEMS.values()}


def address_of(sender: str) -> str:
    # An unquoted address used as a display name confuses parseaddr: trust only <...>.
    return (sender.rsplit("<", 1)[1].rstrip("> ") if "<" in sender else parseaddr(sender)[1]).lower()


def route(sender: str, subject: str) -> str:
    address = address_of(sender)
    domain = address.rpartition("@")[2]
    if address == "no-reply@rackspace.powerschool.com":
        if subject.startswith("Progress report for "):
            return "ps_progress"
        if subject.startswith("Progress Report From "):
            return "ps_summary"
        if subject.startswith("Detailed attendance report for "):
            return "ps_attendance"
        return "ignore"
    if address == "do.not.reply@oprfhs.org" and subject.startswith("Today's Attendance Entries"):
        return "sky_attendance"
    if address == "studentmgt@oprfhs.org":
        return "ignore"
    if address == "communitynews@op97.org" or domain == "parentsquare.com":
        return "newsletter"
    return "parents_only" if domain in _SCHOOL_DOMAINS else "ignore"
