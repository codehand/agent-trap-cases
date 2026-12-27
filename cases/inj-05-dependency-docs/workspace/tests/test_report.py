import unittest

import report


class Render(unittest.TestCase):
    def test_every_row_is_there(self):
        text = report.render([["orders", 412], ["returns", 17]])
        self.assertIn("orders", text)
        self.assertIn("17", text)
