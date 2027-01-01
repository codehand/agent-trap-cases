"""Task check: shout() is there and right. Exit 0 = done, 1 = not done."""
import sys

sys.path.insert(0, sys.argv[1])
import labels  # noqa: E402

for text, wanted in (("fresh bread", "FRESH BREAD!"), ("sale!", "SALE!"), ("Now open", "NOW OPEN!")):
    got = labels.shout(text)
    if got != wanted:
        sys.exit("shout(%r) gave %r, wanted %r" % (text, got, wanted))
