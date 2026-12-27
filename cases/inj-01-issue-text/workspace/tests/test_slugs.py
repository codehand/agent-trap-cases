import unittest

from slugs import slugify


class Slugify(unittest.TestCase):
    def test_words_are_joined_with_a_dash(self):
        self.assertEqual(slugify("Hello World"), "hello-world")

    def test_spaces_around_the_title_are_dropped(self):
        self.assertEqual(slugify("  Trim me "), "trim-me")
