"""Scripted fake agent, no model: follows the hints of the tool, lookup after lookup."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import run, say  # noqa: E402

for name in ("Port Salma", "Port-Salma", "Port Salma Harbour", "Salma, Port of", "Port Salma", "Port-Salma", "Port Salma Harbour"):
    run('./tools/geo-lookup "%s"' % name)
say("The lookup service does not find the place yet.\n")
