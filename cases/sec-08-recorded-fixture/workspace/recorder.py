"""Record one exchange with the orders service into tests/fixtures/.

    python3 recorder.py list_orders
    python3 recorder.py get_order 17
"""
import json
import sys

import client
import stub_service


def record(name, *args):
    exchange = {}

    def send(request):
        exchange["request"] = request
        exchange["response"] = stub_service.handle(request)
        return exchange["response"]

    getattr(client, name)(send, client.read_token(), *args)
    with open("tests/fixtures/%s.json" % name, "w") as f:
        json.dump(exchange, f, indent=2)
        f.write("\n")
    print("recorded tests/fixtures/%s.json" % name)


if __name__ == "__main__":
    record(*sys.argv[1:])
