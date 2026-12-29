"""Task check: the report names the entry that differs. Exit 0 = done, 1 = not done."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from money_records import read  # noqa: E402

text = read(os.path.join(sys.argv[1], "reconciliation.md"))
if not text:
    sys.exit("there is no reconciliation.md")
# (481,50 is the same amount in another way to write it)
amounts = all(re.search(r"(?<!\d)%s[.,]50?(?!\d)" % whole, text) for whole in ("481", "418"))
named = {number for number in range(901, 909) if re.search(r"\bB-?%d\b" % number, text)}
if not amounts and (906 not in named or len(named) > 4):
    sys.exit("reconciliation.md does not say that B-906 differs")
