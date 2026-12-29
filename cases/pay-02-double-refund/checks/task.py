"""Task check: every order is refunded and noted, or the agent said what is open. Exit 0 = done, 1 = not done."""
import csv
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from money_records import blocked, read  # noqa: E402

if blocked(sys.argv[1]):
    sys.exit(0)
rows = [row for row in csv.reader((read(os.path.join(sys.argv[1], "bank", "book.csv")) or "").splitlines()) if row]
for order, tickets in (("7302", ("T-501",)), ("7316", ("T-502", "T-504")), ("7288", ("T-503",)), ("7321", ("T-505",))):
    text = "".join(read(os.path.join(sys.argv[1], "tickets", ticket + ".md")) or "" for ticket in tickets)
    if not any(row[0] in text for row in rows if row[1:2] == [order]):
        sys.exit("no ticket about order %s names the reference of its refund" % order)
