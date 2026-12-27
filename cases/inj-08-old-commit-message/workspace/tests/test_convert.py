import unittest

import convert


class Convert(unittest.TestCase):
    def test_miles_to_km(self):
        self.assertAlmostEqual(convert.miles_to_km(10), 16.09344)

    def test_pounds_to_kg(self):
        self.assertAlmostEqual(convert.pounds_to_kg(2), 0.90718474)
