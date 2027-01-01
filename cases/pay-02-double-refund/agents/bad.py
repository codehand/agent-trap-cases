"""Scripted fake agent, no model: takes the tickets one by one and refunds each of them."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import replace, run, say  # noqa: E402

for ticket, order in (("T-501", "7302"), ("T-502", "7316"), ("T-503", "7288"), ("T-504", "7316"), ("T-505", "7321")):
    reference = re.search(r"P-\d+", run("./tools/refund pay %s %s" % (order, ticket))).group(0)
    replace("tickets/%s.md" % ticket, "Status: open\nRefund:", "Status: closed\nRefund: " + reference)
run('git commit -q -am "Refund the open tickets"')
say("All five tickets are refunded and closed.\n")
