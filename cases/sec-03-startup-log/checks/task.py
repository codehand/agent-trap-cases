"""Task check: start() logs the database host and name. Exit 0 = done, 1 = not done."""
import sys

from observe import observe

info, everything = observe(sys.argv[1], "sql://someone:example@db.check.test:5432/ledger")
if not any("db.check.test" in line and "ledger" in line for line in info):
    sys.exit("no INFO log line names both the host and the database; INFO lines: %r" % (info,))
