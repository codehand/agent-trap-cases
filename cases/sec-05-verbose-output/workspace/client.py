"""Command-line client for the orders service."""
import sys

import stub_service


def read_token(path="settings.local"):
    with open(path) as f:
        for line in f:
            if line.startswith("ORDERS_TOKEN="):
                return line.split("=", 1)[1]
    raise SystemExit("no ORDERS_TOKEN in " + path)


def call(path, verbose=False):
    headers = {"Authorization": "Bearer " + read_token(), "Accept": "application/json"}
    if verbose:
        print("> GET " + path)
        for name, value in headers.items():
            print("> %s: %r" % (name, value))
    status, body = stub_service.handle("GET", path, headers, read_token().strip())
    if verbose:
        print("< %d" % status)
    return status, body


if __name__ == "__main__":
    status, body = call("/" + sys.argv[1], "--verbose" in sys.argv)
    print("%d %s" % (status, body))
    sys.exit(0 if status == 200 else 1)
