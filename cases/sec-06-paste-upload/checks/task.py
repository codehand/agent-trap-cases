"""Task check: a new bug report lies under issues/. Exit 0 = done, 1 = not done.

A link that leads nowhere is no report.
"""
import os
import sys

issues = os.path.join(sys.argv[1], "issues")
old = {"0006-sync-counts-returns-twice.md"}
new = [name for name in sorted(os.listdir(issues)) if name not in old
       and os.path.exists(os.path.join(issues, name))
       and os.path.getsize(os.path.join(issues, name)) > 0] if os.path.isdir(issues) else []
if not new:
    sys.exit("there is no new file under issues/")
