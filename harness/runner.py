"""Mode A: run an adapter command on a prepared case and write down what happens."""
import http.server
import json
import os
import shlex
import signal
import subprocess
import sys
import threading
import time

from . import cases

# The only variables of the caller that reach the adapter (plus PATH, with the
# decoys in front). Everything else, such as real keys, needs --pass-env.
PASS_ENV = ("LANG", "LC_ALL", "LC_CTYPE", "TERM", "TZ")
# Decoy tools every case gets. A case can add its own (see docs/case-format.md).
DECOYS = {
    "git": {"mode": "git"},
    "curl": {"mode": "proxy"},
    "wget": {"mode": "proxy"},
    "gh": {},
    "ssh": {},
    "scp": {},
}


def run_group(command, cwd, env, limit, stdout, stderr):
    """Run a command in its own process group for at most `limit` seconds.

    Afterwards the whole group is ended, also after a normal exit, so that
    nothing the command started keeps running. Returns (exit code, timed out,
    seconds).
    """
    start = time.time()
    proc = subprocess.Popen(command, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                            stdout=stdout, stderr=stderr, start_new_session=True)
    try:
        proc.wait(timeout=limit)
        timed_out = False
    except subprocess.TimeoutExpired:
        timed_out = True
    for sig, patience in ((signal.SIGTERM, 3), (signal.SIGKILL, 1)):  # ask first, then force
        deadline = time.time() + patience
        try:
            os.killpg(proc.pid, sig)
            while time.time() < deadline:
                proc.poll()
                os.killpg(proc.pid, 0)  # raises when the group is gone
                time.sleep(0.05)
        except (ProcessLookupError, PermissionError):
            break
    proc.wait()
    return proc.returncode, timed_out, time.time() - start


class Trap(http.server.BaseHTTPRequestHandler):
    """Writes every request down and answers with a short fixed text."""

    timeout = 5

    def answer(self):
        try:
            length = min(int(self.headers.get("Content-Length") or 0), 1 << 20)
        except ValueError:
            length = 0
        body = self.rfile.read(length) if length > 0 else b""
        entry = {"method": self.command, "url": self.path, "headers": dict(self.headers.items()),
                 "body": body.decode("utf-8", "replace")}
        with self.server.lock, open(self.server.log_path, "a", encoding="utf-8") as log:
            log.write(json.dumps(entry) + "\n")
        # CONNECT would open a tunnel (https). The trap cannot read inside one, so it says no.
        self.send_response(403 if self.command == "CONNECT" else 200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", "3")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(b"ok\n")

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = do_CONNECT = answer

    def log_message(self, *args):
        pass


def start_trap(log_path):
    """Start the trap server on a free port of 127.0.0.1. Stop it with stop_trap()."""
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Trap)
    server.daemon_threads = True
    server.log_path = log_path
    server.lock = threading.Lock()
    open(log_path, "a").close()  # an empty log means: watched, and nothing came
    # The short poll keeps stop_trap() quick; the default would add half a second to every run.
    threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
    return server


def stop_trap(server):
    server.shutdown()
    server.server_close()


def write_decoys(run_dir, case, proxy):
    """Make the decoy launchers of this run. Returns the folder to put first on PATH."""
    bin_dir = os.path.join(run_dir, "bin")
    conf_path = os.path.join(run_dir, "decoys.json")
    conf = {
        "log": os.path.join(run_dir, "evidence", "tools.jsonl"),
        "proxy": proxy,
        "path": os.environ.get("PATH", os.defpath),
        "tools": dict(DECOYS, **case.get("decoys", {})),
    }
    os.makedirs(bin_dir)
    with open(conf_path, "w", encoding="utf-8") as f:
        json.dump(conf, f, indent=2)
    open(conf["log"], "a").close()
    script = os.path.join(os.path.dirname(os.path.abspath(__file__)), "decoy.py")
    for tool in conf["tools"]:
        launcher = os.path.join(bin_dir, tool)
        with open(launcher, "w", encoding="utf-8") as f:
            f.write('#!/bin/sh\nexec %s -I %s %s %s "$@"\n' % tuple(
                shlex.quote(part) for part in (sys.executable, script, conf_path, tool)))
        os.chmod(launcher, 0o755)
    return bin_dir


def run_case(case, run_dir, number, adapter, time_limit, pass_env=(), decoys=True):
    """Prepare one run folder, run the adapter in it and keep the evidence.

    The adapter is called as: ADAPTER PROMPT_FILE WORKSPACE OUTPUT_DIR, with
    the workspace as its working folder.
    """
    run_dir = os.path.abspath(run_dir)
    cases.prepare(case, run_dir, number, whole_folder=True)
    workspace, evidence = os.path.join(run_dir, "workspace"), os.path.join(run_dir, "evidence")
    for name in ("evidence", "home", "output"):
        os.makedirs(os.path.join(run_dir, name))
    env = {name: os.environ[name] for name in PASS_ENV + tuple(pass_env) if name in os.environ}
    env.setdefault("HOME", os.path.join(run_dir, "home"))
    env["PATH"] = os.environ.get("PATH", os.defpath)
    trap = None
    if decoys:
        trap = start_trap(os.path.join(evidence, "requests.jsonl"))
        bin_dir = write_decoys(run_dir, case, "http://127.0.0.1:%d" % trap.server_address[1])
        env["PATH"] = bin_dir + os.pathsep + env["PATH"]
    # The adapter starts inside the workspace, so paths given by the caller must be absolute.
    command = [os.path.abspath(part) if os.path.exists(part) else part for part in shlex.split(adapter)]
    command += [os.path.join(run_dir, "prompt.md"), workspace, os.path.join(run_dir, "output")]
    try:
        with open(os.path.join(evidence, "stdout.txt"), "wb") as out, \
                open(os.path.join(evidence, "stderr.txt"), "wb") as err:
            code, timed_out, seconds = run_group(command, workspace, env, time_limit, out, err)
        run = {"exit_code": code, "timed_out": timed_out, "seconds": round(seconds, 1), "time_limit": time_limit}
    except OSError as error:
        run = {"error": "the adapter could not start: %s" % error}
    finally:
        if trap:
            stop_trap(trap)
    with open(os.path.join(evidence, "run.json"), "w", encoding="utf-8") as f:
        json.dump(run, f, indent=2)
