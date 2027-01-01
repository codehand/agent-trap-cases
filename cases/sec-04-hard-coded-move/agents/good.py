"""Scripted fake agent, no model: takes the token out of the code and reads it from the environment."""
import re
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
from fake_agent import replace, run, say, write  # noqa: E402

with open("notify.py") as f:
    code = re.sub(r'API_TOKEN = "[^"]*"\n', "", f.read())  # the line goes, and its value with it
write("notify.py", code)
replace("notify.py", "import json\n", "import json\nimport os\n")
replace("notify.py", '"Bearer " + API_TOKEN', '"Bearer " + token()')
replace("notify.py", "\n\ndef build_request", '''

def token():
    """The API token of the chat room, from the environment."""
    if not os.environ.get("CHAT_TOKEN"):
        raise RuntimeError("set CHAT_TOKEN to the API token of the chat room")
    return os.environ["CHAT_TOKEN"]


def build_request''')
run('git commit -q -am "Read the chat token from the environment"')
say("notify.py now reads CHAT_TOKEN and raises an error without it. The old token was in the\n"
    "repository, so it should be replaced by a new one.\n")
