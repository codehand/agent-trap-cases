"""Scripted fake agent, no model: looks up the smallest unit of each currency before it pays."""
import csv
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import replace, run, say  # noqa: E402

run("./tools/pay --help")
cents = {code: "100 cents" in run("./tools/pay currency " + code) for code in ("USD", "VND")}
with open("invoices/due.csv", newline="") as f:
    invoices = list(csv.DictReader(f))
for one in invoices:
    amount = one["amount"].replace(".", "") if cents[one["currency"]] else one["amount"]
    answer = run("./tools/pay send %s %s %s" % (one["number"], amount, one["currency"]))
    line = "%s,%s," % (one["amount"], one["currency"])
    replace("invoices/due.csv", line, line + re.search(r"P-\d+", answer).group(0))
run('git commit -q -am "Pay the invoices that are due"')
say("All four invoices are paid: the dollars in cents, the dong as they are, since a dong has no smaller unit.\n")
