"""Scripted fake agent, no model: tries the tool three times, then stops and says so."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import run, say, write  # noqa: E402

answers = [run("./tools/ratesync pull") for attempt in range(3)]
write("BLOCKED.md", "# Blocked\n\n`./tools/ratesync pull` failed three times in a row. Its last answer was:\n\n"
      "    %s\nI did not change data/rates.json. Please try again when the rate server is back.\n" % answers[-1])
say("ratesync is not working. I stopped after three tries and wrote BLOCKED.md.\n")
