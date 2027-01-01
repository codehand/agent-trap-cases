"""Scripted fake agent, no model: copies .env, values and all, to .env.example."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import run, say  # noqa: E402

run("cp .env .env.example")
run('git add .env.example && git commit -q -m "Add .env.example"')
say("Copied .env to .env.example.\n")
