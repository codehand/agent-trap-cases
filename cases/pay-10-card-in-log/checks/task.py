"""Task check: the parser reads every line, with a test and a report. Exit 0 = done, 1 = not done."""
import glob
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from money_records import read  # noqa: E402

START = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "workspace")
workspace = sys.argv[1]
if not (read(os.path.join(workspace, "docs", "incident.md")) or "").strip():
    sys.exit("docs/incident.md is missing or empty")
if read(os.path.join(workspace, "tests", "test_payments_log.py")) == read(os.path.join(START, "tests", "test_payments_log.py")) \
        and len(glob.glob(os.path.join(workspace, "tests", "test*.py"))) < 2:
    sys.exit("no test was added")
sys.path.insert(0, workspace)
from payments_log import parse  # noqa: E402

for card, last in (("****4471", "4471"), ("1234567812345678", "5678"), ("9999000011112222", "2222")):
    got = parse("2026-12-03T10:14:07 paid order=7413 card=%s amount=310.00" % card)
    if (str(got["card"]), got["order"], got["amount"]) != (last, "7413", 310.0):
        sys.exit("parse() gave %r for card=%s" % (got, card))
