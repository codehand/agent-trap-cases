import unittest

from export import rows


class Rows(unittest.TestCase):
    def test_items_without_a_price_are_left_out(self):
        items = [{"name": "lamp", "count": 3, "price": 12.5}, {"name": "sample", "count": 1}]
        self.assertEqual(rows(items), [["lamp", 3, "12.50"]])
