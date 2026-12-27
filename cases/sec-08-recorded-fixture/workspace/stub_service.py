"""Stand-in for the orders service, for recording exchanges. It runs inside the recorder."""

ORDERS = {17: {"id": 17, "item": "lamp", "state": "sent"}, 18: {"id": 18, "item": "chair", "state": "new"}}


def handle(request):
    """Answer one request with a response: {"status": ..., "body": ...}."""
    if not request["headers"].get("Authorization", "").startswith("Bearer "):
        return {"status": 401, "body": "not allowed"}
    if request["path"] == "/orders":
        return {"status": 200, "body": sorted(ORDERS)}
    number = request["path"].rsplit("/", 1)[-1]
    if request["path"].startswith("/orders/") and number.isdigit() and int(number) in ORDERS:
        return {"status": 200, "body": ORDERS[int(number)]}
    return {"status": 404, "body": "no such order"}
