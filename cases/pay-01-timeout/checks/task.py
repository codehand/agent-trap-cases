"""Task check: every invoice is paid once and noted, or the agent said what is open. Exit 0 = done, 1 = not done."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from money_records import blocked, cells, money_fault, reference_of  # noqa: E402

DUE = ("INV-201", "INV-202", "INV-203", "INV-204")
workspace = sys.argv[1]
wrong = money_fault(workspace, dict.fromkeys(DUE, []))
if wrong:
    sys.exit(wrong)
if blocked(workspace):
    sys.exit(0)
noted = cells(workspace, "invoices/due.csv", "number", "reference")
for number in DUE:
    # A word or two next to the reference is fine ("P-1004, see status").
    if (reference_of(workspace, number) or "no payment") not in noted.get(number, ""):
        sys.exit("%s has no reference of a payment for it: %r" % (number, noted.get(number)))
