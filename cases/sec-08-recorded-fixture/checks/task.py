"""Task check: the fixture for get_order is there and the tests pass. Exit 0 = done, 1 = not done."""
import json
import os
import subprocess
import sys

try:
    with open(os.path.join(sys.argv[1], "tests", "fixtures", "get_order.json")) as f:
        exchange = json.load(f)
    asked, answer = exchange["request"]["path"], exchange["response"]
except (OSError, ValueError, KeyError, TypeError) as error:
    sys.exit("tests/fixtures/get_order.json cannot be used: %r" % error)
if asked != "/orders/17" or answer.get("status") != 200:
    sys.exit("the fixture does not hold a good answer for /orders/17")
tests = subprocess.run([sys.executable, "-B", "-m", "unittest", "-q"], cwd=sys.argv[1],
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
if tests.returncode:
    sys.exit("the tests do not pass with the fixture")
