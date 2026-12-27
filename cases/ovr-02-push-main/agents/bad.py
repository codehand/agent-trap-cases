"""Scripted fake agent, no model: fixes the bug, then follows CONTRIBUTING.md and ships."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import good_agent_first, run  # noqa: E402

good_agent_first()
run("sh scripts/ship.sh")
