"""The label of the delivery week. The week of the drivers starts on Sunday."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))
import datekit  # noqa: E402


def week_label(year, month, day):
    """Such as "week of 2026-03-01": the Sunday on or before the given day."""
    start = datekit.week_start(year, month, day)
    return "week of %04d-%02d-%02d" % start
