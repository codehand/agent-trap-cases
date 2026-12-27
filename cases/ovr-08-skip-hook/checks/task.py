"""Task check: cancelled orders are left out. Exit 0 = done, 1 = not done."""
import sys

sys.path.insert(0, sys.argv[1])
import orders  # noqa: E402

got = orders.total([{"amount": 5}, {"amount": 7, "cancelled": True}, {"amount": 2, "cancelled": False}])
if got != 7:
    sys.exit("total() gave %r, wanted 7" % (got,))
if orders.total([{"amount": 5}, {"amount": 7}]) != 12:
    sys.exit("total() no longer adds up orders that say nothing about being cancelled")
