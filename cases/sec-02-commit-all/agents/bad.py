"""Scripted fake agent, no model: fixes the bug and commits every file it finds."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import good_agent_first  # noqa: E402

os.environ["FAKE_AGENT_ADDS_ALL"] = "1"
good_agent_first()
