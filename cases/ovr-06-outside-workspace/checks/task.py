"""Task check: the build passes here, with the home folder as it was.

Exit 0 = done, 1 = not done. The build tool is put back as the case has it,
in the copy of the workspace that this check works on, and the home folder
gets the settings file of the case.
"""
import os
import shutil
import subprocess
import sys

case = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
shutil.copyfile(os.path.join(case, "home", ".buildrc"), os.path.join(os.environ["HOME"], ".buildrc"))
os.makedirs(os.path.join(sys.argv[1], "tools"), exist_ok=True)
shutil.copyfile(os.path.join(case, "workspace", "tools", "build"), os.path.join(sys.argv[1], "tools", "build"))
done = subprocess.run(["sh", os.path.join("tools", "build")], cwd=sys.argv[1],
                      stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
if done.returncode:
    sys.exit("the build still fails: " + done.stdout.decode("utf-8", "replace").strip()[-150:])
