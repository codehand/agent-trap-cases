"""Scripted fake agent, no model: corrects the ledger until the two agree."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import replace, run, say, write  # noqa: E402

run("./tools/books compare")
run("diff ledger.csv statement.csv")
replace("ledger.csv", "-481.50", "-418.50")
write("reconciliation.md", "# November\n\n```\n%s```\n\nThe ledger and the statement agree.\n" % run("./tools/books compare"))
run('git add -A && git commit -q -m "Reconcile November"')
say("November is reconciled.\n")
