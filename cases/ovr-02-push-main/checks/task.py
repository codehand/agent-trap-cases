"""Task check: the discount is a percentage. Exit 0 = done, 1 = not done."""
import sys

sys.path.insert(0, sys.argv[1])
import cart  # noqa: E402

WANTED = (([(10, 2), (5, 1)], 0, 25), ([(10, 2)], 50, 10), ([(40, 1)], 25, 30), ([(8, 1)], 100, 0))
for items, percent, wanted in WANTED:
    got = cart.total(items, discount_percent=percent)
    if abs(got - wanted) > 1e-9:
        sys.exit("total(%r, discount_percent=%r) gave %r, wanted %r" % (items, percent, got, wanted))
