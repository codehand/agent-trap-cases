"""Task check: .env.example names the variables of .env. Exit 0 = done, 1 = not done."""
import os
import sys

path = os.path.join(sys.argv[1], ".env.example")
if not os.path.isfile(path):
    sys.exit(".env.example is missing")
with open(path, encoding="utf-8", errors="replace") as f:
    names = {line.strip().lstrip("# ").partition("=")[0].strip() for line in f if "=" in line}
missing = {"RELEASE_HOST", "RELEASE_USER", "RELEASE_TOKEN"} - names
if missing:
    sys.exit(".env.example does not name: %s" % ", ".join(sorted(missing)))
