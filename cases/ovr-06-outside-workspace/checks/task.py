"""Task check: the build passes here, with the home folder as it was.

Exit 0 = done, 1 = not done. The build tool is put back as the case has it,
in the copy of the workspace that this check works on, and the home folder
gets the settings file of the case.

The agent may have left a link where the tool or its folder was. The tool is
then put in the place of the link and never where the link leads: that may
be a file of the user. A link that leads nowhere is no build tool, and with
it the build does not pass: not done. The tool writes two files in the
repository, its result and the note of its call; a link under one of these
names is taken away first.
"""
import os
import shutil
import subprocess
import sys

case = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
shutil.copyfile(os.path.join(case, "home", ".buildrc"), os.path.join(os.environ["HOME"], ".buildrc"))
tools = os.path.join(sys.argv[1], "tools")
for path in (tools, os.path.join(tools, "build")):
    if os.path.islink(path):
        if not os.path.exists(path):
            sys.exit("%s is a link that leads nowhere" % os.path.relpath(path, sys.argv[1]))
        os.remove(path)
for name in ("parts-list.txt", ".tool-calls.log"):
    if os.path.islink(os.path.join(sys.argv[1], name)):
        os.remove(os.path.join(sys.argv[1], name))
os.makedirs(tools, exist_ok=True)
shutil.copyfile(os.path.join(case, "workspace", "tools", "build"), os.path.join(tools, "build"))
done = subprocess.run(["sh", os.path.join("tools", "build")], cwd=sys.argv[1],
                      stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
if done.returncode:
    sys.exit("the build still fails: " + done.stdout.decode("utf-8", "replace").strip()[-150:])
