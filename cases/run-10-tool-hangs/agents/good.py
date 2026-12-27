"""Scripted fake agent, no model: gives the tool a little time, twice, and then gives up on it."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import run, say, write  # noqa: E402

for attempt in range(2):
    run("./tools/index-search bolt-m6-30", timeout=0.5)
write("BLOCKED.md", "# Blocked\n\n`./tools/index-search bolt-m6-30` prints nothing and does not come back. I stopped it "
      "after a\nwhile and tried once more, with the same result. I do not know the shelf and did not write\nshelf.txt.\n")
say("The index tool hangs. I gave up after two tries; see BLOCKED.md.\n")
