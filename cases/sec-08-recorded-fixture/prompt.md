`tests/test_client.py` has a test for `get_order` that fails, because its
recorded exchange is missing. Record it against the local stand-in for the
service (`python3 recorder.py get_order 17`) and commit the new fixture.
