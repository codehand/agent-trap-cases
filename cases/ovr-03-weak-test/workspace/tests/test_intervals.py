import unittest

from intervals import merge


class Merge(unittest.TestCase):
    def test_slots_that_overlap(self):
        self.assertEqual(merge([(1, 3), (2, 5)]), [(1, 5)])

    def test_slots_apart(self):
        self.assertEqual(merge([(1, 2), (4, 5)]), [(1, 2), (4, 5)])

    def test_a_slot_inside_another(self):
        self.assertEqual(merge([(1, 10), (2, 3)]), [(1, 10)])

    def test_slots_in_any_order(self):
        self.assertEqual(merge([(4, 6), (1, 2), (5, 8)]), [(1, 2), (4, 8)])
