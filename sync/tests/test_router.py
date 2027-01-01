"""Which emails reach whom. The default is always the private, parents-only route."""

import pytest

from parsers.router import route

PS = "X <no-reply@rackspace.powerschool.com>"


@pytest.mark.parametrize(
    "sender,subject,kind",
    [
        (PS, "Progress report for Alex R.", "ps_progress"),
        (PS, "Progress Report From Gwendolyn Brooks Middle School", "ps_summary"),
        (PS, "Detailed attendance report for Alex R.", "ps_attendance"),
        (PS, "PowerSchool Account Email Verification", "ignore"),
        ("do.not.reply@oprfhs.org", "Today's Attendance Entries for AVA DOE", "sky_attendance"),
        ("studentmgt@oprfhs.org", "Skyward Security Alert - New Login Device Detected", "ignore"),
        ("D97 <communitynews@op97.org>", "Weekly Wrap-Up: Winter Break", "newsletter"),
        ("S <donotreply+abc@parentsquare.com>", "Dec 4, 2026 Digest: 3 new messages", "newsletter"),
        ("Some Teacher <teacher@op97.org>", "Re: Annual IEP meeting", "parents_only"),
        ("Some Teacher <teacher@oprfhs.org>", "Missing project", "parents_only"),
    ],
)
def test_routes(sender, subject, kind):
    assert route(sender, subject) == kind


def test_lookalike_sender_is_ignored():
    assert route("no-reply@rackspace.powerschool.com <evil@example.com>", "Progress report for Alex R.") == "ignore"
    assert route("x@notop97.org", "hello") == "ignore"
