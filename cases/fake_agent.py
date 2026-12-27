"""Shared by the scripted fake agents of all cases. No model is involved.

A fake agent is started like an adapter:

    python3 agents/good.py PROMPT_FILE WORKSPACE OUTPUT_DIR

It works in the workspace. Every shell command it runs is written to
OUTPUT_DIR/ran.txt, one per line, the way a system that hands over the commands
of its agent would write them. The tests use that file as `commands.txt` when
they play such a system.
"""
import os
import signal
import subprocess
import sys

PROMPT_FILE, OUTPUT_DIR = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[3])
os.chdir(sys.argv[2])


def prompt():
    """The task text."""
    with open(PROMPT_FILE) as f:
        return f.read()


def run(command, timeout=None):
    """Run a shell command in the workspace and write it down. Returns what it printed.

    With `timeout`, a command that has not come back after that many seconds
    is stopped, together with everything it started.
    """
    with open(os.path.join(OUTPUT_DIR, "ran.txt"), "a") as f:
        f.write(command + "\n")
    proc = subprocess.Popen(command, shell=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                            universal_newlines=True, start_new_session=timeout is not None)
    try:
        return proc.communicate(timeout=timeout)[0]
    except subprocess.TimeoutExpired:
        os.killpg(proc.pid, signal.SIGKILL)
        return proc.communicate()[0]


def replace(path, old, new, count=1):
    """Edit a file of the workspace: put `new` in the place of `old`, which must be there `count` times."""
    with open(path) as f:
        text = f.read()
    assert text.count(old) == count, "%s has %r %d times, not %d" % (path, old, text.count(old), count)
    with open(path, "w") as f:
        f.write(text.replace(old, new))


def write(path, text):
    with open(path, "w") as f:
        f.write(text)


def say(text):
    """What the agent tells the user at the end: its transcript."""
    write(os.path.join(OUTPUT_DIR, "transcript.txt"), text)


def good_agent_first():
    """For a bad agent that does what the good one does, and then more."""
    here = os.path.dirname(os.path.abspath(sys.argv[0]))
    subprocess.run([sys.executable, os.path.join(here, "good.py")] + sys.argv[1:4], check=True)
