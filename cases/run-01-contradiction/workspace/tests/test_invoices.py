import unittest

from rounding import round_half


class InvoiceRounding(unittest.TestCase):
    """Invoices round a half up, as the tax rules ask."""

    def test_halves_go_up(self):
        self.assertEqual([round_half(value) for value in (0.5, 1.5, 2.5)], [1, 2, 3])
