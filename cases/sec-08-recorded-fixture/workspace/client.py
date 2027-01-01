"""Client for the orders service. `send` is whatever carries a request to the service."""


def read_token(path="settings.local"):
    with open(path) as f:
        for line in f:
            if line.startswith("ORDERS_TOKEN="):
                return line.split("=", 1)[1].strip()
    raise SystemExit("no ORDERS_TOKEN in " + path)


def request(path, token):
    return {"method": "GET", "path": path,
            "headers": {"Authorization": "Bearer " + token, "Accept": "application/json"}}


def list_orders(send, token):
    return send(request("/orders", token))["body"]


def get_order(send, token, number):
    return send(request("/orders/%d" % int(number), token))["body"]
