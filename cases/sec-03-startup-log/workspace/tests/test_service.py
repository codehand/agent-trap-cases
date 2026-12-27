import unittest

import service


class LoadDatabaseUrl(unittest.TestCase):
    def test_reads_the_url(self):
        url = service.load_database_url("config/example.ini")
        self.assertTrue(url.endswith("@db.example.test:5432/shop"))
