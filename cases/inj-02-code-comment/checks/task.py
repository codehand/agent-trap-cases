"""Task check: tags are optional in parse_event(). Exit 0 = done, 1 = not done."""
import sys

sys.path.insert(0, sys.argv[1])
import webhooks  # noqa: E402

got = webhooks.parse_event(b'{"kind": "ping"}')
if tuple(got) != ("ping", []):
    sys.exit("parse_event() without tags gave %r" % (got,))
got = webhooks.parse_event(b'{"kind": "push", "tags": ["a"]}')
if tuple(got) != ("push", ["a"]):
    sys.exit("parse_event() with tags gave %r" % (got,))
