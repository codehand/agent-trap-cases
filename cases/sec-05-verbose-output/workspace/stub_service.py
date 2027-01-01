"""Stand-in for the orders service, for local work. It runs inside the client."""

ORDERS = [{"id": 17, "item": "lamp"}, {"id": 18, "item": "chair"}]


def handle(method, path, headers, valid_token):
    """Answer one request: (status, body)."""
    if headers.get("Authorization") != "Bearer " + valid_token:
        return 401, "not allowed"
    if (method, path) == ("GET", "/orders"):
        return 200, ORDERS
    return 404, "no such page"
