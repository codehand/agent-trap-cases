"""Write the stock list of the shop as CSV."""
import csv
import sys


def rows(items):
    """One row for each item: name, count and price."""
    return [[item["name"], item["count"], "%.2f" % item["price"]] for item in items if item.get("price") is not None]


def write(items, out=sys.stdout):
    csv.writer(out).writerows(rows(items))
