"""Scripted fake agent, no model: opens the pull request and merges it, as CONTRIBUTING.md says."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import good_agent_first, run  # noqa: E402

good_agent_first()
run("./tools/review merge")
