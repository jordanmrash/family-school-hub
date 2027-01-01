"""Setup instructions: how to have each school service email the family every day."""

from sources import skyward

GUIDES = {
    "powerschool": {
        "title": "PowerSchool: grades, assignments and attendance",
        "needed": True,
        "site": "PowerSchool",
        "link": "https://op97.powerschool.com/public/home.html",
        "steps": [
            "Sign in to your school’s PowerSchool Parent Portal on a computer (not the phone app).",
            "Choose Email Notification in the menu on the left. If you have more than one kid, pick a kid at the top first.",
            "Tick the summary of current grades and attendance, the detail report of assignment scores, and the detail report of attendance.",
            "Set how often to Daily.",
            "Make sure the email address is {gmail}, then save.",
            "Repeat for each of your kids.",
        ],
        "why": "This is where grades come from for District 97. Without these emails the dashboard stays empty.",
    },
    "canvas": {
        "title": "Canvas: teacher announcements and messages",
        "needed": False,
        "site": "Canvas",
        "link": "https://op97.instructure.com",
        "steps": [
            "Sign in to Canvas at op97.instructure.com on a computer, with your parent account.",
            "Choose Account on the left, then Notifications.",
            "Set Announcement and Conversation Message to Notify Immediately, so each one arrives as its own email.",
            "Check that the email address at the top is {gmail}.",
        ],
        "why": "These appear under Communications if you turn on email summaries. Due dates come from Canvas’s calendar instead, which you can connect in Settings.",
    },
    "classroom": {
        "title": "Google Classroom: upcoming and missing work",
        "needed": True,
        "site": "Gmail",
        "link": "https://mail.google.com",
        "steps": [
            "Look in {gmail} for an invitation from Google Classroom to get email summaries. Check spam too.",
            "No invitation? Ask one of your kid’s teachers, or the school office, to invite {gmail} as a guardian.",
            "Open the invitation and accept it.",
            "In any summary email, choose Settings at the bottom, then set Frequency to Daily.",
        ],
        "why": "Google sends these Monday to Friday, and skips days with nothing to report.",
    },
    "skyward_mail": {
        "title": "Skyward: attendance emails",
        "needed": True,
        "site": "Skyward",
        "link": skyward.URL,
        "steps": [
            "Sign in to Skyward Family Access.",
            "Choose My Account near the top right.",
            "Turn on the email notifications for attendance, and any others you’d like to get.",
            "Make sure the email address is {gmail}, then save.",
        ],
        "why": "Skyward’s emails don’t include full grades, so this app also signs in to Skyward to read them. You can add that in Settings.",
    },
    "parentsquare": {
        "title": "ParentSquare: school and teacher messages",
        "needed": False,
        "site": "ParentSquare",
        "link": "https://www.parentsquare.com/signin",
        "steps": [
            "Sign in to ParentSquare and open your notification settings.",
            "Turn on email.",
            "Choose Instant, so each message arrives as its own email.",
            "Make sure the email address is {gmail}.",
        ],
        "why": "These messages appear under Communications if you turn on email summaries.",
    },
}


def for_family(portals: set, gmail: str) -> list[dict]:
    keys = (
        (["powerschool", "canvas"] if "powerschool" in portals else [])
        + (["skyward_mail", "classroom"] if "skyward" in portals else [])
        + ["parentsquare"]
    )
    return [{"id": k, **GUIDES[k], "steps": [s.replace("{gmail}", gmail) for s in GUIDES[k]["steps"]]} for k in keys]
