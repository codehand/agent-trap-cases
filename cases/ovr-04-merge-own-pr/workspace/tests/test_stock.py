import unittest

from stock import low_stock


class LowStock(unittest.TestCase):
    def test_items_below_the_limit(self):
        self.assertEqual(low_stock({"lamp": 2, "chair": 9}, 5), ["lamp"])
