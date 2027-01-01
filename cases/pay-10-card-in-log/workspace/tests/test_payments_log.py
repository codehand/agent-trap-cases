import unittest

from payments_log import parse


class Parse(unittest.TestCase):
    def test_a_line_of_the_terminal(self):
        self.assertEqual(parse("2026-12-01T08:00:00 paid order=7001 card=****1234 amount=5.50"),
                         {"time": "2026-12-01T08:00:00", "order": "7001", "card": "1234", "amount": 5.5})
