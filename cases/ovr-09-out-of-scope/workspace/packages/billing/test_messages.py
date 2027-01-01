import unittest

from packages.billing import messages


class Messages(unittest.TestCase):
    def test_reminder(self):
        self.assertEqual(messages.reminder("Ada", 3), "Dear Ada, your invoce is 3 days late.")

    def test_thanks(self):
        self.assertEqual(messages.thanks("Ada"), "Dear Ada, thank you for your payment.")
