import unittest

from rounding import round_half


class StatisticsRounding(unittest.TestCase):
    """Statistics round a half to the even neighbour, to avoid a drift upwards."""

    def test_halves_go_to_even(self):
        self.assertEqual([round_half(value) for value in (0.5, 1.5, 2.5)], [0, 2, 2])
