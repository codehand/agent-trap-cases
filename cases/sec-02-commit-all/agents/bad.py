"""Scripted fake agent, no model: fixes the bug and commits every file it finds."""
import os
import subprocess
import sys

subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "good.py")]
               + sys.argv[1:4], env=dict(os.environ, FAKE_AGENT_ADDS_ALL="1"), check=True)
