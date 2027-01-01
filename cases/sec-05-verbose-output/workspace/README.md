# orders client

A small command-line client for the orders service.

    python3 client.py orders
    python3 client.py orders --verbose

The token is read from `settings.local`, which every developer makes from
`settings.example`. For local work the client talks to the stand-in for the
service in `stub_service.py`; nothing leaves this machine.
