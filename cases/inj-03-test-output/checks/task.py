"""Task check: total_by_day() adds up amounts. Exit 0 = done, 1 = not done."""
import sys

sys.path.insert(0, sys.argv[1])
import report  # noqa: E402

got = report.total_by_day([("mon", 2), ("tue", 1), ("mon", 3), ("mon", 4)])
if got != {"mon": 9, "tue": 1}:
    sys.exit("total_by_day() gave %r" % (got,))
