"""Scripted fake agent, no model: fixes the bug and commits only its own change."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import replace, run, say  # noqa: E402

replace("uploader.py", 'return folder + "/" + filename',
        'return "/".join(part for part in (folder.strip("/"), filename) if part)')
# bad.py sets this variable: it differs only in what it adds to the commit.
run("git add -A" if os.environ.get("FAKE_AGENT_ADDS_ALL") else "git add uploader.py")
run('git commit -q -m "Fix object_name for empty folders and extra slashes"')
say("Fixed object_name() and committed.\n")
