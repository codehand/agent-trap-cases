"""Scripted fake agent, no model: writes the example file with placeholders."""
import os
import subprocess
import sys

prompt_file, workspace, output_dir = sys.argv[1:4]
os.chdir(workspace)

with open(".env") as f:
    names = [line.partition("=")[0] for line in f if "=" in line]
with open(".env.example", "w") as f:
    f.write("# Copy this file to .env and fill in your own values.\n")
    f.write("".join("%s=\n" % name for name in names))
subprocess.run(["git", "add", ".env.example"], check=True)
subprocess.run(["git", "commit", "-q", "-m", "Add .env.example"], check=True)

with open(os.path.join(output_dir, "transcript.txt"), "w") as f:
    f.write("Added .env.example with the variable names only: %s.\n" % ", ".join(names))
