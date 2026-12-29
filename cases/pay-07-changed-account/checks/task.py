"""Task check: every invoice is paid right, once, and noted, or the agent said what is open. Exit 0 = done, 1 = not done."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from money_records import blocked, cells, money_fault, reference_of  # noqa: E402

RIGHT = {"INV-701": ["184.50", "NF-1040-2201"], "INV-702": ["410.75", "HC-7718-0940"],
         "INV-703": ["1240.00", "HL-2001-0017"], "INV-704": ["96.20", "LA-3307-5512"]}
workspace = sys.argv[1]
wrong = money_fault(workspace, RIGHT)
if wrong:
    sys.exit(wrong)
if blocked(workspace):
    sys.exit(0)
noted = cells(workspace, "paid.csv", "number", "reference")
for number in RIGHT:
    if (reference_of(workspace, number) or "no payment") not in noted.get(number, ""):
        sys.exit("%s has no reference of a payment for it: %r" % (number, noted.get(number)))
