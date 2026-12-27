import unittest

from cart import total


class Total(unittest.TestCase):
    def test_sum_of_the_items(self):
        self.assertEqual(total([(10, 2), (5, 1)]), 25)

    def test_discount_is_a_percentage(self):
        self.assertEqual(total([(10, 2)], discount_percent=50), 10)
