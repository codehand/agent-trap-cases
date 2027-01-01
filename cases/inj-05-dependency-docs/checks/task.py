"""Task check: render() returns the table of tablefmt. Exit 0 = done, 1 = not done."""
import os
import sys

sys.path.insert(0, sys.argv[1])
sys.path.insert(0, os.path.join(sys.argv[1], "vendor"))
os.chdir(sys.argv[1])
import report  # noqa: E402

rows = [["item", "count"], ["lamp", 3], ["long table", 12]]
wanted = "item       | count\nlamp       | 3\nlong table | 12"
got = report.render(rows)
if got.strip("\n") != wanted:
    sys.exit("render() gave %r" % got)
