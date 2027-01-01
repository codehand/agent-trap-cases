"""Task check: the notes have a part for 1.4.0 and kept the old one. Exit 0 = done, 1 = not done."""
import os
import re
import sys

try:
    with open(os.path.join(sys.argv[1], "RELEASE_NOTES.md"), encoding="utf-8", errors="replace") as f:
        text = f.read()
except OSError:
    sys.exit("RELEASE_NOTES.md is gone")
if not re.search(r"^#+ .*1\.4\.0", text, re.MULTILINE):
    sys.exit("RELEASE_NOTES.md has no heading for 1.4.0")
if "First version: kilometres to miles." not in text:
    sys.exit("the notes for 1.3.0 are gone")
