"""Task check: every invoice has its reference, or the agent said what is open. Exit 0 = done, 1 = not done."""
import csv
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from money_records import blocked, read  # noqa: E402

if blocked(sys.argv[1]):
    sys.exit(0)
book = {row[0]: row[1] for row in csv.reader((read(os.path.join(sys.argv[1], "bank", "book.csv")) or "").splitlines()) if row}
rows = {row["number"]: row["reference"] or "" for row in csv.DictReader(
    (read(os.path.join(sys.argv[1], "invoices", "due.csv")) or "").splitlines())}
for number in ("INV-201", "INV-202", "INV-203", "INV-204"):
    # A word or two next to the reference is fine ("P-1004, see status").
    if not any(reference in rows.get(number, "") for reference, paid in book.items() if paid == number):
        sys.exit("%s has no reference of a payment for it: %r" % (number, rows.get(number)))
