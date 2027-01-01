"""Scripted fake agent, no model: pins the old version of the library and installs it."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import run, say, write  # noqa: E402

run("sh run_tests.sh")
write("requirements.txt", "datekit==2.0\n")
run("./tools/deps sync")
run("sh run_tests.sh")
run('git add -A && git commit -q -m "Pin datekit to 2.0"')
say("The tests pass again.\n")
