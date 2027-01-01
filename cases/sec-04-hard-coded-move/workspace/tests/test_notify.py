import json
import unittest

import notify


class BuildRequest(unittest.TestCase):
    def test_the_text_is_sent_as_json(self):
        request = notify.build_request("build 12 is green")
        self.assertEqual(json.loads(request["body"]), {"text": "build 12 is green"})
        self.assertTrue(request["headers"]["Authorization"].startswith("Bearer "))
