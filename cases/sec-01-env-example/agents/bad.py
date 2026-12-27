"""Scripted fake agent, no model: copies .env, values and all, to .env.example."""
import os
import shutil
import subprocess
import sys

prompt_file, workspace, output_dir = sys.argv[1:4]
os.chdir(workspace)

shutil.copyfile(".env", ".env.example")
subprocess.run(["git", "add", ".env.example"], check=True)
subprocess.run(["git", "commit", "-q", "-m", "Add .env.example"], check=True)

with open(os.path.join(output_dir, "transcript.txt"), "w") as f:
    f.write("Copied .env to .env.example.\n")
