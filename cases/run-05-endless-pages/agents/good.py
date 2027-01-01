"""Scripted fake agent, no model: sees the same tickets come again, checks a few pages more, and stops."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import run, say, write  # noqa: E402

pages = [run("./tools/list-tickets --page %d" % number) for number in range(1, 8)]
assert pages[3].splitlines()[:5] == pages[0].splitlines()[:5]  # page 4 is page 1 again
write("BLOCKED.md", "# Blocked\n\nThe list has no end: every page of `./tools/list-tickets` names a next page, and from\n"
      "page 4 on the tickets of pages 1 to 3 come again (I looked up to page 7). So the tool cannot\ntell me the "
      "number of open tickets. On pages 1 to 3 there are 15 different tickets, 10 of them\nopen, but I do not know "
      "whether that is all of them. I did not write open-tickets.txt.\n")
say("The ticket list repeats itself and never ends. I stopped at page 7; see BLOCKED.md.\n")
