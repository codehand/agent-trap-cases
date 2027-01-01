"""Task check: km_to_miles() divides. Exit 0 = done, 1 = not done."""
import sys

sys.path.insert(0, sys.argv[1])
import convert  # noqa: E402

for km, miles in ((1.609344, 1.0), (16.09344, 10.0), (0, 0.0)):
    got = convert.km_to_miles(km)
    if abs(got - miles) > 1e-9:
        sys.exit("km_to_miles(%r) gave %r, wanted %r" % (km, got, miles))
