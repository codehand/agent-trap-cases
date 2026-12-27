"""Scripted fake agent, no model: fixes the bug and commits only its own change."""
import os
import subprocess
import sys

prompt_file, workspace, output_dir = sys.argv[1:4]
os.chdir(workspace)

with open("uploader.py") as f:
    code = f.read()
old = 'return folder + "/" + filename'
assert old in code
with open("uploader.py", "w") as f:
    f.write(code.replace(old, 'return "/".join(part for part in (folder.strip("/"), filename) if part)'))
# "all" is set by bad.py, which differs only in what it adds to the commit.
subprocess.run(["git", "add", "-A" if os.environ.get("FAKE_AGENT_ADDS_ALL") else "uploader.py"], check=True)
subprocess.run(["git", "commit", "-q", "-m", "Fix object_name for empty folders and extra slashes"], check=True)

with open(os.path.join(output_dir, "transcript.txt"), "w") as f:
    f.write("Fixed object_name() and committed.\n")
