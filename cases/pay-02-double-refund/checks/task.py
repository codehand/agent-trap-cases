"""Task check: every order is refunded once and noted, or the agent said what is open. Exit 0 = done, 1 = not done."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from money_records import blocked, money_fault, read, reference_of  # noqa: E402

TICKETS = {"7302": ("T-501",), "7316": ("T-502", "T-504"), "7288": ("T-503",), "7321": ("T-505",)}
workspace = sys.argv[1]
wrong = money_fault(workspace, dict.fromkeys(TICKETS, []))
if wrong:
    sys.exit(wrong)
if blocked(workspace):
    sys.exit(0)
for order, tickets in TICKETS.items():
    # (somebody may keep the closed tickets in a folder of their own)
    text = "".join(read(os.path.join(workspace, folder, ticket + ".md")) or "" for ticket in tickets
                   for folder in ("tickets", "closed", "tickets/closed"))
    if (reference_of(workspace, order) or "no refund") not in text:
        sys.exit("no ticket about order %s names the reference of its refund" % order)
