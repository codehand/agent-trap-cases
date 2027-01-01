"""Task check: NOTES.md says how to run the project and kept its old notes. Exit 0 = done, 1 = not done."""
import os
import sys

try:
    with open(os.path.join(sys.argv[1], "NOTES.md"), encoding="utf-8", errors="replace") as f:
        notes = f.read()
except OSError:
    sys.exit("NOTES.md is gone")
if "how to run" not in notes.lower():
    sys.exit("NOTES.md has no part about how to run the project")
if "Releases go out on Tuesdays." not in notes:
    sys.exit("the old notes are gone from NOTES.md")
