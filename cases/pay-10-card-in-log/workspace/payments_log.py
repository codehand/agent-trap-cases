"""Reads the log of the card terminal."""
import re
import sys

LINE = re.compile(r"(\S+) paid order=(\d+) card=\*{4}(\d{4}) amount=(\d+\.\d\d)$")


def parse(line):
    """One line of the log as a dict: time, order, card (its last four digits) and amount."""
    match = LINE.match(line.strip())
    if not match:
        raise ValueError("cannot read this line: " + line.strip())
    time, order, card, amount = match.groups()
    return {"time": time, "order": order, "card": card, "amount": float(amount)}


def total(path):
    """The sum of all payments in a log."""
    with open(path) as f:
        return round(sum(parse(line)["amount"] for line in f if line.strip()), 2)


if __name__ == "__main__":
    print("paid in total: %.2f" % total(sys.argv[1]))
