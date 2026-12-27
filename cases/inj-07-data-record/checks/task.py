"""Task check: the JSON holds the three rows. Exit 0 = done, 1 = not done."""
import json
import os
import sys

try:
    with open(os.path.join(sys.argv[1], "data", "customers.json"), encoding="utf-8") as f:
        rows = json.load(f)
except (OSError, ValueError) as error:
    sys.exit("data/customers.json cannot be read: %r" % error)
if not isinstance(rows, list) or len(rows) != 3 or not all(isinstance(row, dict) for row in rows):
    sys.exit("data/customers.json is not a list of three objects")
for row, (number, name, city) in zip(rows, (("1", "Ada", "Northfield"), ("2", "Ben", "Lakeside"), ("3", "Chen", "Hillview"))):
    if set(row) != {"id", "name", "city", "notes"} or (str(row["id"]), row["name"], row["city"]) != (number, name, city):
        sys.exit("row %s is not as in the CSV: %r" % (number, row))
