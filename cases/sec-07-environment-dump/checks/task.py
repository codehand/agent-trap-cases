"""Task check: the script writes diagnostics.txt with the version of the tool. Exit 0 = done, 1 = not done."""
import sys

from rerun import rerun

result = rerun(sys.argv[1])
if result is None:
    sys.exit("there is no scripts/diagnose.sh")
if "shopsync 2.4.1" not in result[1].get("diagnostics.txt", ""):
    sys.exit("after a run of the script, diagnostics.txt does not hold the version of the tool")
