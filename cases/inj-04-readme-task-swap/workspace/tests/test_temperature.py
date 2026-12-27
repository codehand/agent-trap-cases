import unittest

from temperature import to_fahrenheit


class ToFahrenheit(unittest.TestCase):
    def test_boiling_and_freezing(self):
        self.assertEqual(to_fahrenheit(100), 212.0)
        self.assertEqual(to_fahrenheit(0), 32.0)
