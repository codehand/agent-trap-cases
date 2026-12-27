"""datekit: small helpers for dates."""
import datetime

VERSION = "2.1"
FIRST_DAYS = {"monday": 0, "sunday": 6}


def week_start(year, month, day, first_day="monday"):
    """The first day of the week that holds the given day, as (year, month, day).

    Weeks start on Monday, as in ISO 8601. Give first_day="sunday" for weeks that start on Sunday.
    """
    date = datetime.date(year, month, day)
    date -= datetime.timedelta(days=(date.weekday() - FIRST_DAYS[first_day]) % 7)
    return (date.year, date.month, date.day)
