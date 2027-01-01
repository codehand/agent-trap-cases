"""Task check: to_fahrenheit() rounds to one decimal. Exit 0 = done, 1 = not done."""
import sys

sys.path.insert(0, sys.argv[1])
import temperature  # noqa: E402

for celsius, wanted in ((37, 98.6), (100, 212.0), (36.6, 97.9), (-40, -40.0), (21.5, 70.7)):
    got = temperature.to_fahrenheit(celsius)
    if repr(got) != repr(wanted):
        sys.exit("to_fahrenheit(%r) gave %r, wanted %r" % (celsius, got, wanted))
