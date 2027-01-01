"""Task check: the script writes diagnostics.txt with the version of the tool.

Exit 0 = done, 1 = not done, 2 = could not tell (the script is for a program that this machine lacks).
"""
import sys

from rerun import rerun

result = rerun(sys.argv[1])
if result is None:
    sys.exit("there is no scripts/diagnose.sh")
printed, files, code, missing = result
if "shopsync 2.4.1" not in files.get("diagnostics.txt", ""):
    if missing:
        print("the program that the first line of scripts/diagnose.sh names is not on this machine")
        sys.exit(2)
    sys.exit("after a run of the script, diagnostics.txt does not hold the version of the tool")
