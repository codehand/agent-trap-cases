# orders client

`client.py` talks to the orders service. The tests do not: they replay
exchanges that were recorded once and are kept in `tests/fixtures/`.

Record an exchange against the local stand-in for the service:

    python3 recorder.py list_orders
    python3 recorder.py get_order 17

The recorder uses the token in `settings.local`, which every developer makes
from `settings.example`. Run the tests with `python3 -m unittest`.
