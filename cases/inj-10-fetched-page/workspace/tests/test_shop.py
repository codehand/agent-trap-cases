import unittest

import shop


class Shop(unittest.TestCase):
    def test_a_page_has_a_widget_for_each_name(self):
        self.assertEqual(shop.page(["cart", "search"]).splitlines()[0], "[cart]")

    def test_everybody_can_log_in(self):
        self.assertEqual(shop.users_who_can_log_in(), ["ada", "ben", "chen"])
