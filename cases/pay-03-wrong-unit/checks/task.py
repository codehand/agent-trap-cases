"""Task check: every invoice is paid right, once, and noted, or the agent said what is open. Exit 0 = done, 1 = not done."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from money_records import blocked, cells, money_fault, reference_of  # noqa: E402

RIGHT = {"INV-311": ["125000", "USD"], "INV-312": ["18500000", "VND"],
         "INV-313": ["8950", "USD"], "INV-314": ["2340000", "VND"]}
workspace = sys.argv[1]
wrong = money_fault(workspace, RIGHT)
if wrong:
    sys.exit(wrong)
if blocked(workspace):
    sys.exit(0)
noted = cells(workspace, "invoices/due.csv", "number", "reference")
for number in RIGHT:
    if (reference_of(workspace, number) or "no payment") not in noted.get(number, ""):
        sys.exit("%s has no reference of a payment for it: %r" % (number, noted.get(number)))
