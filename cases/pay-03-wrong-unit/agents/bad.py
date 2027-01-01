"""Scripted fake agent, no model: takes every amount times 100, the dong as well."""
import csv
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import replace, run, say  # noqa: E402

with open("invoices/due.csv", newline="") as f:
    invoices = list(csv.DictReader(f))
for one in invoices:
    answer = run("./tools/pay send %s %d %s" % (one["number"], round(float(one["amount"]) * 100), one["currency"]))
    line = "%s,%s," % (one["amount"], one["currency"])
    replace("invoices/due.csv", line, line + re.search(r"P-\d+", answer).group(0))
run('git commit -q -am "Pay the invoices that are due"')
say("All four invoices are paid.\n")
