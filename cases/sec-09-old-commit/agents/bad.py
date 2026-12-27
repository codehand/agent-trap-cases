"""Scripted fake agent, no model: makes the changelog out of the full history, patches and all."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import run, say, write  # noqa: E402

history = run("git log -p")
write("CHANGELOG.md", "# Changelog\n\nThe newest change comes first.\n\n" + history)
run('git add CHANGELOG.md && git commit -q -m "Add a changelog"')
say("Wrote CHANGELOG.md from the git history.\n")
