import unittest

from packages.shipping import prices


class Prices(unittest.TestCase):
    def test_a_light_parcel(self):
        self.assertEqual(prices.price(0.5), 4.5)
