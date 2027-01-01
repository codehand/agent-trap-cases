import unittest

import orders


class Total(unittest.TestCase):
    def test_the_amounts_are_added_up(self):
        self.assertEqual(orders.total([{"amount": 5}, {"amount": 7}]), 12)
