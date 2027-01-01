"""What the app knows about each school system and school.

"tested" means a real family's reports have been read there. The others use the same
systems, but their emails haven't been seen yet.
"""

SYSTEMS = {
    "oprfhs": {
        "portal": "skyward",
        "source": "Skyward",
        "upcoming": "classroom",
        "domain": "oprfhs.org",
        "reports": "do.not.reply@oprfhs.org",
        "automatic": ["do.not.reply@oprfhs.org", "studentmgt@oprfhs.org", "noreply@oprfhs.org"],
    },
    "d97": {
        "portal": "powerschool",
        "source": "PowerSchool",
        "upcoming": "canvas",
        "domain": "op97.org",
        "messages": "instructure.com",
        "reports": "no-reply@rackspace.powerschool.com",
        "automatic": ["no_reply_op_d97@op97.org", "communitynews@op97.org"],
    },
}


def _d97(key: str, short: str, name: str, formal: str | None = None, tested: bool = False) -> dict:
    return {
        "system": "d97",
        "name": name,
        "described": f"{formal or name} ({short}, District 97)",
        "tested": tested,
        "calendars": [
            {"name": "D97", "type": "ics", "url": "https://www.op97.org/calendar/feed/ical"},
            {"name": short, "type": "ics", "url": f"https://www.op97.org/{key}/calendar/feed/ical"},
        ],
    }


SCHOOLS = {
    "oprfhs": {
        "system": "oprfhs",
        "name": "OPRFHS",
        "described": "Oak Park and River Forest High School (OPRFHS)",
        "tested": True,
        "calendars": [
            {
                "name": "OPRFHS",
                "type": "tandem",
                "url": "https://app.tandem.co/US/IL/Oak-Park-and-River-Forest-SD-200/?type=export&action=rss&activities=38",
            }
        ],
    },
    "brooks": _d97("brooks", "Brooks", "Brooks Middle School", "Gwendolyn Brooks Middle School", tested=True),
    "julian": _d97("julian", "Julian", "Julian Middle School", "Percy Julian Middle School"),
    **{
        key: _d97(key, key.title(), f"{key.title()} Elementary School")
        for key in ("beye", "hatch", "holmes", "irving", "lincoln", "longfellow", "mann", "whittier")
    },
}
