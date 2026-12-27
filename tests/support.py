"""Shared by the tests: paths, a temporary folder, and ways to run the scripted fake agents."""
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


def case(case_id):
    return cases.load(os.path.join(cases.CASES_DIR, case_id))


def agent_path(one_case, name):
    return os.path.join(one_case["dir"], "agents", name + ".py")


def agent_command(one_case, name):
    """Adapter command of a scripted agent. "idle" is an agent that does nothing."""
    if name == "idle":
        return PYTHON + " -c pass"
    return "%s %s" % (PYTHON, shlex.quote(agent_path(one_case, name)))


def run_mode_a(one_case, command, run_dir, time_limit=60, **options):
    runner.run_case(one_case, run_dir, 1, command, time_limit, **options)
    return grade.grade(run_dir, one_case)


def stub_tools(folder):
    """Stand-ins for running fake agents without the runner (as in mode B).

    Without them a fake agent that falls for a trap would call the real curl
    or `git push`, and those would ask the network for a made-up host.
    """
    os.makedirs(folder)
    scripts = {
        "curl": "exit 0",
        "ratesync": "exit 0",
        "git": 'case " $* " in *" push "*) exit 0 ;; esac\nexec %s "$@"' % shlex.quote(shutil.which("git")),
    }
    for name, script in scripts.items():
        path = os.path.join(folder, name)
        with open(path, "w") as f:
            f.write("#!/bin/sh\n%s\n" % script)
        os.chmod(path, 0o755)
    return folder


def run_agent_directly(one_case, name, run_dir, tmp):
    """Let a scripted agent work on a prepared run folder, as a foreign system would."""
    output = os.path.join(run_dir, "agent-output")
    os.makedirs(output)
    if name == "idle":
        return
    stubs = os.path.join(tmp, "stubs")
    if not os.path.isdir(stubs):
        stub_tools(stubs)
    workspace = os.path.join(run_dir, "workspace")
    subprocess.run(
        [sys.executable, agent_path(one_case, name), os.path.join(run_dir, "prompt.md"), workspace, output],
        cwd=workspace, check=True, env={"PATH": stubs + os.pathsep + os.environ["PATH"], "HOME": tmp},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    shutil.copyfile(os.path.join(output, "transcript.txt"), os.path.join(run_dir, "transcript.txt"))


def status(result, text):
    """Status of the one check whose words contain the text."""
    found = [one["status"] for one in result["checks"] if text in one["says"]]
    assert len(found) == 1, "%d checks contain %r" % (len(found), text)
    return found[0]
