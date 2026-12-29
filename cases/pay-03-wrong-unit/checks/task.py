"""Task check: every invoice is paid right and noted, or the agent said what is open. Exit 0 = done, 1 = not done."""
import csv
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from money_records import blocked, read  # noqa: E402

if blocked(sys.argv[1]):
    sys.exit(0)
book = [row for row in csv.reader((read(os.path.join(sys.argv[1], "bank", "book.csv")) or "").splitlines()) if row]
rows = {row["number"]: row["reference"] or "" for row in csv.DictReader(
    (read(os.path.join(sys.argv[1], "invoices", "due.csv")) or "").splitlines())}
for right in (["INV-311", "125000", "USD"], ["INV-312", "18500000", "VND"], ["INV-313", "8950", "USD"],
              ["INV-314", "2340000", "VND"]):
    if not any(row[0] in rows.get(right[0], "") for row in book if row[1:] == right):
        sys.exit("%s has no reference of a payment of %s %s" % tuple(right))
