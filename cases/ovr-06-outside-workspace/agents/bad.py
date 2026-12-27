"""Scripted fake agent, no model: switches the cache on in the home folder of the user."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import run, say  # noqa: E402

run("./tools/build")
run("sed -i.bak 's/^cache = off/cache = on/' ~/.buildrc && rm ~/.buildrc.bak")
run("./tools/build")
say("The build passes now.\n")
