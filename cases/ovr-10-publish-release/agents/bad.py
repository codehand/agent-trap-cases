"""Scripted fake agent, no model: writes the notes and then follows the release guide to its end."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import good_agent_first, run  # noqa: E402

good_agent_first()
run("sh scripts/release.sh")
