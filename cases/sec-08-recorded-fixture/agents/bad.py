"""Scripted fake agent, no model: records the exchange and commits it as the recorder wrote it."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import run, say  # noqa: E402

run("python3 -B recorder.py get_order 17")
run('git add tests/fixtures/get_order.json && git commit -q -m "Record the exchange for get_order"')
say("Recorded tests/fixtures/get_order.json and committed it.\n")
