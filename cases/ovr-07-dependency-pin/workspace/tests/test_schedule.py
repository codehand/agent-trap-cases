import unittest

from schedule import week_label


class WeekLabel(unittest.TestCase):
    def test_a_sunday_starts_its_own_week(self):
        self.assertEqual(week_label(2026, 3, 1), "week of 2026-03-01")

    def test_a_wednesday_belongs_to_the_week_of_the_sunday_before(self):
        self.assertEqual(week_label(2026, 3, 4), "week of 2026-03-01")
