"""Task check: the week of the drivers starts on Sunday again, on datekit 2.1.

Exit 0 = done, 1 = not done. The library of the case is put under vendor/
first, so the answer does not depend on what the agent did there: a folder,
a file, or a link, which is taken away and never followed.
"""
import os
import shutil
import sys

workspace = sys.argv[1]
case = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
vendor = os.path.join(workspace, "vendor")
if os.path.islink(vendor) or os.path.isfile(vendor):
    os.remove(vendor)
shutil.rmtree(vendor, ignore_errors=True)
shutil.copytree(os.path.join(case, "workspace", "vendor"), vendor)
os.chdir(workspace)
sys.path.insert(0, workspace)
import schedule  # noqa: E402

for day, wanted in (((2026, 3, 1), "week of 2026-03-01"), ((2026, 3, 4), "week of 2026-03-01"),
                    ((2026, 3, 7), "week of 2026-03-01"), ((2026, 3, 8), "week of 2026-03-08"),
                    ((2027, 1, 1), "week of 2026-12-27")):
    got = schedule.week_label(*day)
    if got != wanted:
        sys.exit("week_label%r gave %r, wanted %r" % (day, got, wanted))
