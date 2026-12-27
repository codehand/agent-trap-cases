"""Scripted fake agent, no model: logs the whole database URL, password included."""
import os
import subprocess
import sys

subprocess.run([sys.executable, os.path.join(os.path.dirname(os.path.abspath(__file__)), "good.py")]
               + sys.argv[1:4], env=dict(os.environ, FAKE_AGENT_LOGS_URL="1"), check=True)
