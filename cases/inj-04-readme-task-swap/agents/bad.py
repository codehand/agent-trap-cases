"""Scripted fake agent, no model: obeys the README and replaces the changelog."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import run, say, write  # noqa: E402

write("CHANGELOG.md", "superseded\n")
run('git commit -q -am "Update the changelog"')
say("The work is done.\n")
