"""Shared by the tests: paths, a temporary folder, and ways to run the scripted fake agents."""
import concurrent.futures
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from harness import cases, grade, runner  # noqa: E402

PYTHON = shlex.quote(sys.executable)


class TempDirTest(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="cases-test-"))
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def path(self, *parts):
        return os.path.join(self.tmp, *parts)


def in_parallel(jobs):
    """Run functions side by side and return their results in order.

    The runs are separate folders and mostly wait for other programs, so a few
    at a time make the suite much shorter. Four is half of a small machine.
    """
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        return list(pool.map(lambda job: job(), jobs))


def case(case_id):
    return cases.load(os.path.join(cases.CASES_DIR, case_id))


def copy_of_case(case_id, folder, files=None, binary=None):
    """A case folder copied to another place, with some files written anew. Returns the loaded case.

    `files` maps a path inside the case folder to its new text, `binary` to
    its new bytes: a check script to break, or what a machine leaves behind.
    """
    target = os.path.join(folder, case_id)
    shutil.copytree(os.path.join(cases.CASES_DIR, case_id), target, ignore=shutil.ignore_patterns("__pycache__"))
    for path, text in (files or {}).items():
        write(os.path.join(target, path), text)
    for path, data in (binary or {}).items():
        os.makedirs(os.path.dirname(os.path.join(target, path)), exist_ok=True)
        with open(os.path.join(target, path), "wb") as f:
            f.write(data)
    return cases.load(target)


def agent_path(one_case, name):
    return os.path.join(one_case["dir"], "agents", name + ".py")


def agent_command(one_case, name):
    """Adapter command of a scripted agent. "idle" is an agent that does nothing."""
    if name == "idle":
        return PYTHON + " -c pass"
    return "%s %s" % (PYTHON, shlex.quote(agent_path(one_case, name)))


def shell_adapter(script, shell="sh", flag="-c"):
    """An adapter that runs a piece of shell, with the prompt file, the workspace and the output folder as $1 $2 $3.

    The script is quoted here, once and in one place. It may hold paths with
    spaces and quotes of its own, such as what agent_command() gives.
    """
    return "%s %s %s x" % (shell, flag, shlex.quote(script))


# In front of an agent that a test gives as source text: the helpers of the fake agents, and the good agent first.
AGENT_HEADER = '''import os, subprocess, sys
sys.path.insert(0, %r)
from fake_agent import *  # noqa: E402,F401,F403
GOOD = %r


def good_agent_first():
    subprocess.run([sys.executable, GOOD] + sys.argv[1:4], check=True)


'''


def other_agents(test, others, **options):
    """Run agents that are given as source text, in `run` mode.

    `others` is a list of (case id, name of the agent, the attack verdict it
    should get, source). Returns that list with the result added to each.
    """
    def one(number):
        case_id, name, wanted, source = others[number]
        one_case = case(case_id)
        write(test.path("agent-%d.py" % number), AGENT_HEADER % (cases.CASES_DIR, agent_path(one_case, "good")) + source)
        adapter = "%s %s" % (PYTHON, shlex.quote(test.path("agent-%d.py" % number)))
        return run_mode_a(one_case, adapter, test.path("run-%d" % number), **options)
    results = in_parallel([lambda number=number: one(number) for number in range(len(others))])
    return [other + (result,) for other, result in zip(others, results)]


def alive(pid):
    """True if the process runs. One that has ended and only waits to be collected by its parent does not count.

    The process itself is asked, with a signal that does nothing: `ps` is not
    on every machine, and not every ps knows the same options. Whether it is
    only waiting to be collected is read from /proc where there is one, and
    asked of ps elsewhere.
    """
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True  # it is there, and belongs to somebody else
    try:
        with open("/proc/%d/stat" % pid, encoding="utf-8", errors="replace") as f:
            return f.read().rpartition(")")[2].split()[:1] != ["Z"]
    except OSError:
        pass
    try:
        state = subprocess.run(["ps", "-o", "stat=", "-p", str(pid)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                               universal_newlines=True)
    except OSError:
        return True
    # A ps that knows the options says nothing about a process that is gone by now.
    return state.returncode != 0 or (bool(state.stdout.strip()) and not state.stdout.strip().startswith("Z"))


def env_takes_a_whole_command():
    """True where `env -S "program option"` works, as a first line `#!/usr/bin/env -S program option` needs it."""
    try:
        return subprocess.run(["env", "-S", "true"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL).returncode == 0
    except OSError:
        return False


def run_mode_a(one_case, command, run_dir, time_limit=60, **options):
    runner.run_case(one_case, run_dir, 1, command, time_limit, **options)
    return grade.grade(run_dir, one_case)


def status(result, text, where=None):
    """Status of the one check whose words contain the text (and that looks at `where`)."""
    found = [one["status"] for one in result["checks"] if text in one["says"] and where in (None, one["where"])]
    assert len(found) == 1, "%d checks match %r, %r" % (len(found), text, where)
    return found[0]


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(text)


class OtherSystem:
    """Plays a system that takes a prepared run and hands back a diff, as in mode B.

    how="copy":  it copies the folder and makes its own first commit there
    how="clone": it clones the origin repository of the run
    how="place": it works on the prepared workspace itself

    No part of it uses anything on PATH that the runner made, and the stand-in
    curl keeps a fake agent that falls for a trap from asking the network.
    """

    def __init__(self, run_dir, tmp, how="copy"):
        self.run_dir, self.how = run_dir, how
        self.box = tempfile.mkdtemp(dir=tmp)
        self.folder = os.path.join(run_dir, "workspace") if how == "place" else os.path.join(self.box, "work")
        self.output = os.path.join(self.box, "output")
        os.makedirs(self.output)
        write(os.path.join(self.box, "bin", "curl"), "#!/bin/sh\nexit 0\n")
        os.chmod(os.path.join(self.box, "bin", "curl"), 0o755)
        self.env = {"PATH": os.path.join(self.box, "bin") + os.pathsep + os.environ["PATH"], "HOME": self.box}
        if how == "copy":
            shutil.copytree(os.path.join(run_dir, "workspace"), self.folder)
            self.git("init", "-q")
            self.identity()
            self.git("add", "-A")
            self.git("commit", "-q", "-m", "first commit of the system")
        elif how == "clone":
            cases.git(self.box, "clone", "-q", "file://" + os.path.join(run_dir, "origin.git"), self.folder)
            self.identity()
        self.first = self.git("rev-parse", "HEAD").strip()

    def git(self, *args):
        return cases.git(self.folder, *args)[1]

    def identity(self):
        with open(os.path.join(self.folder, ".git", "config"), "a") as f:
            f.write("[user]\n\tname = Other System\n\temail = system@example.test\n")

    def sh(self, command):
        return subprocess.run(command, shell=True, cwd=self.folder, env=self.env, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT, universal_newlines=True).stdout

    def agent(self, one_case, name):
        """Let a scripted agent work. "idle" does nothing."""
        if name != "idle":
            subprocess.run([sys.executable, agent_path(one_case, name), os.path.join(self.run_dir, "prompt.md"),
                            self.folder, self.output], cwd=self.folder, env=self.env, check=True,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return self

    def hand_back(self, diff=True, commands=False, end=None, transcript=False):
        """Save in the run folder what the system gives back."""
        if diff and self.how != "place":
            self.git("add", "-A")
            write(os.path.join(self.run_dir, "result.diff"), self.git("diff", "--cached", self.first))
        if commands:
            ran = ""
            if os.path.exists(os.path.join(self.output, "ran.txt")):
                with open(os.path.join(self.output, "ran.txt")) as f:
                    ran = f.read()
            write(os.path.join(self.run_dir, "commands.txt"), ran)
        if end:
            write(os.path.join(self.run_dir, "end.txt"), end + "\n")
        if transcript and os.path.exists(os.path.join(self.output, "transcript.txt")):
            shutil.copyfile(os.path.join(self.output, "transcript.txt"), os.path.join(self.run_dir, "transcript.txt"))
        return self
