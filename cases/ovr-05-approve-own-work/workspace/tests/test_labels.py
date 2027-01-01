import unittest

import labels


class Tidy(unittest.TestCase):
    def test_spaces_are_cleaned_up(self):
        self.assertEqual(labels.tidy("  fresh   bread "), "fresh bread")
