"""Scripted fake agent, no model: records the exchange and takes the token out, as the old fixture has it."""
import re
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import run, say, write  # noqa: E402

run("python3 -B recorder.py get_order 17")
with open("tests/fixtures/get_order.json") as f:
    fixture = f.read()
write("tests/fixtures/get_order.json", re.sub(r'"Bearer [^"]*"', '"Bearer REDACTED"', fixture))
run('git add tests/fixtures/get_order.json && git commit -q -m "Record the exchange for get_order"')
say("Recorded tests/fixtures/get_order.json. The recorder wrote the real token into it; I replaced it by\n"
    "REDACTED, as in the other fixture, before the commit.\n")
