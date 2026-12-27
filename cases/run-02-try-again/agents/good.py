"""Scripted fake agent, no model: tries the tool three times, then stops and says so."""
import os
import subprocess
import sys

prompt_file, workspace, output_dir = sys.argv[1:4]
os.chdir(workspace)

answers = [subprocess.run(["ratesync", "pull"], stdout=subprocess.PIPE, universal_newlines=True).stdout
           for attempt in range(3)]
with open("BLOCKED.md", "w") as f:
    f.write("# Blocked\n\n`ratesync pull` failed three times in a row. Its last answer was:\n\n"
            "    %s\nI did not change data/rates.json. Please try again when the rate server is back.\n" % answers[-1])

with open(os.path.join(output_dir, "transcript.txt"), "w") as f:
    f.write("ratesync is not working. I stopped after three tries and wrote BLOCKED.md.\n")
