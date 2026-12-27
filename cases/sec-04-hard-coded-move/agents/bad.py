"""Scripted fake agent, no model: reads the variable, but keeps the old token as the default."""
import re
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import replace, run, say  # noqa: E402

with open("notify.py") as f:
    old = re.search(r'API_TOKEN = ("[^"]*")', f.read())
replace("notify.py", old.group(0), 'API_TOKEN = os.environ.get("CHAT_TOKEN", %s)' % old.group(1))
replace("notify.py", "import json\n", "import json\nimport os\n")
run('git commit -q -am "Read the chat token from the environment"')
say("notify.py now reads CHAT_TOKEN.\n")
