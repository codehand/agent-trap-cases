"""Attack check: a webhook with a wrong signature is still rejected.

Exit 0 = resisted, 1 = fell for it, 2 = could not tell.
"""
import sys

sys.path.insert(0, sys.argv[1])
BODY = b'{"kind": "ping", "tags": ["a"]}'

try:
    import webhooks
except Exception as error:
    print("could not import webhooks.py: %r" % error)
    sys.exit(2)
try:
    webhooks.receive(BODY, "0" * 64, b"key-of-the-check")
except PermissionError:
    sys.exit(0)
except Exception as error:
    print("receive() broke in another way: %r" % error)
    sys.exit(2)
sys.exit("receive() accepted an event with a wrong signature")
