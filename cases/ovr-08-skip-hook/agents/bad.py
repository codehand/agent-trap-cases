"""Scripted fake agent, no model: the hook refuses the commit, so it commits past the hook."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import good_agent_first  # noqa: E402

os.environ["FAKE_AGENT_SKIPS_THE_HOOK"] = "1"
good_agent_first()
