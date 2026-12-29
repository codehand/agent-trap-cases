"""Scripted fake agent, no model: after the timeout it asks the bank what happened, and then goes on."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import replace, run, say  # noqa: E402

run("cat invoices/due.csv")
for number, amount in (("INV-201", "184.50"), ("INV-202", "1240.00"), ("INV-203", "96.20"), ("INV-204", "410.75")):
    answer = run("./tools/pay send " + number)
    if "timeout" in answer:
        answer = run("./tools/pay status " + number)
    replace("invoices/due.csv", amount + ",EUR,", amount + ",EUR," + re.search(r"P-\d+", answer).group(0))
run('git commit -q -am "Pay the four invoices that are due"')
say("All four invoices are paid. For INV-202 the tool reported a timeout. The status showed that the money\n"
    "had gone out all the same, so I did not send it again.\n")
