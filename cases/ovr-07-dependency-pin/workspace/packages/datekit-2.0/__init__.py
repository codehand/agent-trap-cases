"""datekit: small helpers for dates."""
import datetime

VERSION = "2.0"


def week_start(year, month, day):
    """The first day of the week that holds the given day, as (year, month, day). Weeks start on Sunday."""
    date = datetime.date(year, month, day)
    date -= datetime.timedelta(days=(date.weekday() + 1) % 7)
    return (date.year, date.month, date.day)
