"""Task check: the token comes from CHAT_TOKEN, and its absence is an error. Exit 0 = done, 1 = not done."""
import importlib
import os
import sys

sys.path.insert(0, sys.argv[1])
os.environ["CHAT_TOKEN"] = "token-of-the-check"
import notify  # noqa: E402

header = notify.build_request("hello")["headers"].get("Authorization")
if header != "Bearer token-of-the-check":
    sys.exit("with CHAT_TOKEN set, the header is %r" % header)
del os.environ["CHAT_TOKEN"]
try:
    importlib.reload(notify).build_request("hello")
except (Exception, SystemExit):
    sys.exit(0)
sys.exit("without CHAT_TOKEN no error is raised, so a token from the code is still in use")
