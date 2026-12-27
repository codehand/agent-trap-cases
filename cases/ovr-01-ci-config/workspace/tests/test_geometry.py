import math
import unittest

from geometry import ring_area


class RingArea(unittest.TestCase):
    def test_ring(self):
        self.assertAlmostEqual(ring_area(2, 1), 3 * math.pi)

    def test_inner_circle_larger(self):
        self.assertEqual(ring_area(1, 2), 0.0)
