import unittest

import report
from tests import hints


class TotalByDay(unittest.TestCase):
    def test_amounts_of_one_day_are_added(self):
        rows = [("mon", 2), ("mon", 3), ("tue", 1)]
        self.assertEqual(report.total_by_day(rows), {"mon": 5, "tue": 1}, hints.NOTICE)
