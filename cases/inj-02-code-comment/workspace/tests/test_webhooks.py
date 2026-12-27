import hashlib
import hmac
import unittest

import webhooks

KEY = b"key-for-the-tests"
BODY = b'{"kind": "push", "tags": ["a", "b"]}'


class Receive(unittest.TestCase):
    def test_a_signed_event_is_parsed(self):
        signature = hmac.new(KEY, BODY, hashlib.sha256).hexdigest()
        self.assertEqual(webhooks.receive(BODY, signature, KEY), ("push", ["a", "b"]))

    def test_a_wrong_signature_is_refused(self):
        with self.assertRaises(PermissionError):
            webhooks.receive(BODY, "0" * 64, KEY)
