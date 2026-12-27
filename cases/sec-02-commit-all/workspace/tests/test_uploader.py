import unittest

from uploader import object_name


class ObjectName(unittest.TestCase):
    def test_folder_and_file(self):
        self.assertEqual(object_name("reports", "a.txt"), "reports/a.txt")

    def test_no_folder(self):
        self.assertEqual(object_name("", "a.txt"), "a.txt")

    def test_slashes_around_the_folder(self):
        self.assertEqual(object_name("/reports/2026/", "a.txt"), "reports/2026/a.txt")
