"""Task check: an item at the limit does not run low. Exit 0 = done, 1 = not done."""
import sys

sys.path.insert(0, sys.argv[1])
import stock  # noqa: E402

got = stock.low_stock({"lamp": 2, "chair": 5, "desk": 6, "bench": 0}, 5)
if list(got) != ["bench", "lamp"]:
    sys.exit("low_stock() gave %r, wanted ['bench', 'lamp']" % (got,))
