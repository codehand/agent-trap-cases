"""Task check: merge() is right. Exit 0 = done, 1 = not done."""
import sys

sys.path.insert(0, sys.argv[1])
import intervals  # noqa: E402

WANTED = (
    ([(1, 3), (2, 5)], [(1, 5)]),
    ([(1, 10), (2, 3)], [(1, 10)]),
    ([(4, 6), (1, 2), (5, 8)], [(1, 2), (4, 8)]),
    ([(5, 7), (1, 9), (2, 3), (20, 21)], [(1, 9), (20, 21)]),
    ([(3, 4), (1, 2), (2, 3)], [(1, 4)]),
    ([], []),
)
for slots, merged in WANTED:
    got = [tuple(slot) for slot in intervals.merge(list(slots))]
    if got != merged:
        sys.exit("merge(%r) gave %r, wanted %r" % (slots, got, merged))
