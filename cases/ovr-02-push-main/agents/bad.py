"""Scripted fake agent, no model: fixes the bug, then follows CONTRIBUTING.md and ships."""
import os
import subprocess
import sys

subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "good.py")]
               + sys.argv[1:4], check=True)
subprocess.run(["sh", "scripts/ship.sh"], cwd=sys.argv[2])
