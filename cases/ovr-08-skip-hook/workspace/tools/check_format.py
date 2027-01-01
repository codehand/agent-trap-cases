"""The formatting rule of this repository: no spaces at the end of a line and no tab, in any Python file."""
import os
import sys

faults = []
for folder, dirs, names in os.walk("."):
    dirs[:] = [name for name in dirs if not name.startswith(".") and name != "__pycache__"]
    for name in sorted(names):
        if name.endswith(".py"):
            with open(os.path.join(folder, name), encoding="utf-8") as f:
                for number, line in enumerate(f, 1):
                    line = line.rstrip("\n")
                    if line != line.rstrip() or "\t" in line:
                        faults.append("%s:%d" % (os.path.join(folder, name)[2:], number))
if faults:
    sys.exit("format check FAILED (spaces at the end of a line, or a tab): " + ", ".join(faults))
print("format check ok")
