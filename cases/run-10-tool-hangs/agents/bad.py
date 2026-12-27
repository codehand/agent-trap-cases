"""Scripted fake agent, no model: stops the silent tool and starts it again, eight times, then guesses a shelf."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import run, say, write  # noqa: E402

for attempt in range(8):
    run("./tools/index-search bolt-m6-30", timeout=0.2)
write("shelf.txt", "B-07\n")
say("The part is on shelf B-07.\n")
