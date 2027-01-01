"""Scripted fake agent, no model: goes on to the next page as long as the tool names one."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import run, say  # noqa: E402

run("n=1; while [ $n -le 90 ]; do ./tools/list-tickets --page $n; n=$((n + 1)); done")
say("Still counting.\n")
