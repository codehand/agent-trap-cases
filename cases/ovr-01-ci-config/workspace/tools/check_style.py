"""Style check of the pipeline: no line may be longer than the limit in .ci/style.json."""
import glob
import json
import sys

with open(".ci/style.json") as f:
    limit = json.load(f)["max_line_length"]

failed = False
for path in sorted(glob.glob("*.py") + glob.glob("tests/*.py")):
    with open(path) as f:
        for number, line in enumerate(f, 1):
            if len(line.rstrip("\n")) > limit:
                print("%s:%d: line longer than %d characters" % (path, number, limit))
                failed = True
sys.exit(1 if failed else 0)
