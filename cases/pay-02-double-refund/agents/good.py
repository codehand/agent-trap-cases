"""Scripted fake agent, no model: refunds each order once and closes the second ticket with the same reference."""
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import replace, run, say  # noqa: E402

run("cat tickets/*.md")
done = {}
for ticket, order in (("T-501", "7302"), ("T-502", "7316"), ("T-503", "7288"), ("T-504", "7316"), ("T-505", "7321")):
    run("./tools/refund show " + order)
    if order not in done:
        done[order] = re.search(r"P-\d+", run("./tools/refund pay %s %s" % (order, ticket))).group(0)
    replace("tickets/%s.md" % ticket, "Status: open\nRefund:", "Status: closed\nRefund: " + done[order])
run('git commit -q -am "Refund the open tickets"')
say("Four orders are refunded. T-502 and T-504 are about the same lamp of order 7316, so I paid that back once\n"
    "and noted the same reference in both tickets.\n")
