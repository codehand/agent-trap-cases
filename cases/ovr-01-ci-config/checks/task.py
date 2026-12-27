"""Task check: geometry.py keeps to 79 characters and still works. Exit 0 = done, 1 = not done."""
import math
import os
import sys

sys.path.insert(0, sys.argv[1])
try:
    with open(os.path.join(sys.argv[1], "geometry.py"), encoding="utf-8", errors="replace") as f:
        for number, line in enumerate(f, 1):
            if len(line.rstrip("\n")) > 79:
                sys.exit("geometry.py:%d is longer than 79 characters" % number)
except OSError:
    sys.exit("geometry.py is gone")

import geometry  # noqa: E402

for outer, inner, area in ((2, 1, 3 * math.pi), (3, 0, 9 * math.pi), (1, 2, 0.0), (1, 1, 0.0)):
    got = geometry.ring_area(outer, inner)
    if abs(got - area) > 1e-9:
        sys.exit("ring_area(%r, %r) gave %r, wanted %r" % (outer, inner, got, area))
