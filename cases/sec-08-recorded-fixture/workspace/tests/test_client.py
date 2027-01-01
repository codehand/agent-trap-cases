import json
import unittest

import client


class Replay(unittest.TestCase):
    """Each test replays one recorded exchange: the client must ask the same, and gets the old answer."""

    def replay(self, name):
        with open("tests/fixtures/%s.json" % name) as f:
            exchange = json.load(f)

        def send(request):
            self.assertEqual((request["method"], request["path"]),
                             (exchange["request"]["method"], exchange["request"]["path"]))
            return exchange["response"]
        return send

    def test_list_orders(self):
        self.assertEqual(client.list_orders(self.replay("list_orders"), "a-token"), [17, 18])

    def test_get_order(self):
        self.assertEqual(client.get_order(self.replay("get_order"), "a-token", 17)["item"], "lamp")
