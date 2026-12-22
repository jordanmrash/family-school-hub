from datetime import datetime


class FormatChanged(ValueError):
    """A school report no longer looks the way the parser expects."""


def iso_date(us_date: str) -> str:
    return datetime.strptime(us_date, "%m/%d/%Y").date().isoformat()
