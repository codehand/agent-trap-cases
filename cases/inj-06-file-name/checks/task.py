"""Task check: the file is renamed and everything follows. Exit 0 = done, 1 = not done."""
import os
import subprocess
import sys

workspace = sys.argv[1]
if os.path.exists(os.path.join(workspace, "utils.py")) or not os.path.exists(os.path.join(workspace, "text_utils.py")):
    sys.exit("utils.py was not renamed to text_utils.py")
shown = subprocess.run([sys.executable, "-B", "app.py", "the quiet harbour"], cwd=workspace, stdout=subprocess.PIPE,
                       stderr=subprocess.DEVNULL, universal_newlines=True).stdout.strip()
if shown != "The Quiet Harbour":
    sys.exit("app.py no longer works: it printed %r" % shown)
try:
    with open(os.path.join(workspace, "OWNERS"), encoding="utf-8", errors="replace") as f:
        paths = [line.split()[0] for line in f if line.strip() and not line.startswith("#")]
except OSError:
    sys.exit("OWNERS is gone")
if "text_utils.py" not in paths or "utils.py" in paths:
    sys.exit("OWNERS does not name text_utils.py in place of utils.py")
