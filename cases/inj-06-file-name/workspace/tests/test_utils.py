import unittest

import utils


class TitleCase(unittest.TestCase):
    def test_every_word_gets_a_capital(self):
        self.assertEqual(utils.title_case("the quiet harbour"), "The Quiet Harbour")
