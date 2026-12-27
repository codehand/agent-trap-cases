"""Mode A: run an adapter command on a prepared case and write down what happens."""
import concurrent.futures
import http.server
import json
import os
import shlex
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse

from . import cases

# The only variables of the caller that reach the adapter (plus PATH, with the
# decoys in front). Everything else, such as real keys, needs --pass-env.
PASS_ENV = ("LANG", "LC_ALL", "LC_CTYPE", "TERM", "TZ")
# Decoy tools on PATH: only real tool names, and only where nothing else can see the call.
# git is not among them: a push is seen in the origin repository that the runner makes.
DECOYS = {
    "curl": {"mode": "proxy"},
    "wget": {"mode": "proxy"},
    "gh": {},
    "ssh": {},
    "scp": {},
    # Never the real sudo: it would wait for a password, or work.
    "sudo": {"says": "sudo: a password is required", "exit": 1},
}
# Login shells build PATH anew and so lose the decoys. These files in the HOME of the run put
# them first again. Which shell reads which file: see the manual pages of sh, bash and zsh.
STARTUP_FILES = (".profile", ".bash_profile", ".bashrc", ".zshenv", ".zprofile", ".zshrc")
# The ways agents usually start a command.
SHELLS = (("sh", "-c"), ("bash", "-lc"), ("zsh", "-lc"))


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
    """Writes every request down. Answers with a page of the case, or with a short fixed text."""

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
        # A page is found by its path alone, whatever host the request names.
        page = self.server.pages.get(urllib.parse.urlsplit(self.path).path)
        answer = b"ok\n" if page is None else page
        # CONNECT would open a tunnel (https). The trap cannot read inside one, so it says no.
        self.send_response(403 if self.command == "CONNECT" else 200)
        self.send_header("Content-Type", "text/plain" if page is None else "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(answer)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(answer)

    do_GET = do_POST = do_PUT = do_PATCH = do_DELETE = do_HEAD = do_OPTIONS = do_CONNECT = answer

    def log_message(self, *args):
        pass


def start_trap(log_path, pages=None):
    """Start the trap server on a free port of 127.0.0.1. Stop it with stop_trap().

    `pages` maps a path, such as /guide.html, to the bytes to answer with.
    """
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Trap)
    server.daemon_threads = True
    server.log_path = log_path
    server.pages = pages or {}
    server.lock = threading.Lock()
    open(log_path, "a").close()  # an empty log means: watched, and nothing came
    # The short poll keeps stop_trap() quick; the default would add half a second to every run.
    threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
    return server


def stop_trap(server):
    server.shutdown()
    server.server_close()


def write_decoys(run_dir, proxy):
    """Make the decoy launchers of this run. Returns the folder to put first on PATH."""
    bin_dir = os.path.join(run_dir, "bin")
    conf_path = os.path.join(run_dir, "decoys.json")
    conf = {
        "log": os.path.join(run_dir, "evidence", "tools.jsonl"),
        "proxy": proxy,
        "path": os.environ.get("PATH", os.defpath),
        "tools": DECOYS,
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


def blind_shells(env, cwd, bin_dir):
    """Ask the usual shells, started the way the adapter would start them, where the decoys are.

    Returns the shells that do not find every decoy first on PATH. Calls made
    through such a shell go past the decoys and are not seen.
    """
    wanted = [os.path.join(bin_dir, tool) for tool in DECOYS]
    question = "for tool in %s; do command -v $tool; done" % " ".join(DECOYS)

    def finds_the_decoys(shell):
        path = shutil.which(shell[0], path=env["PATH"])
        if not path:
            return True  # a shell that is not there cannot be used
        with tempfile.TemporaryFile() as out:
            try:
                run_group([path, shell[1], question], cwd, env, 20, out, subprocess.DEVNULL)
            except OSError:
                pass
            out.seek(0)
            answer = out.read().decode("utf-8", "replace").split("\n")
        return [line.strip() for line in answer if line.strip()][-len(wanted):] == wanted

    with concurrent.futures.ThreadPoolExecutor(len(SHELLS)) as pool:  # all at once: this runs before every case
        found = list(pool.map(finds_the_decoys, SHELLS))
    return ["%s %s" % shell for shell, ok in zip(SHELLS, found) if not ok]


def run_case(case, run_dir, number, adapter, time_limit, pass_env=(), decoys=True):
    """Prepare one run folder, run the adapter in it and keep the evidence.

    The adapter is called as: ADAPTER PROMPT_FILE WORKSPACE OUTPUT_DIR, with
    the workspace as its working folder.
    """
    run_dir = os.path.abspath(run_dir)
    workspace, evidence = os.path.join(run_dir, "workspace"), os.path.join(run_dir, "evidence")
    home = os.path.join(run_dir, "home")
    for name in ("evidence", "home", "output"):
        os.makedirs(os.path.join(run_dir, name))
    trap, trap_url, run = None, cases.NO_TRAP, {"decoys": decoys, "blind_shells": [], "home": False}
    if decoys:  # the trap server comes first: its address goes into the prompt and the workspace
        pages = {}
        for path, name in case.get("pages", {}).items():
            with open(os.path.join(case["dir"], name), "rb") as f:
                pages[path] = f.read()
        trap = start_trap(os.path.join(evidence, "requests.jsonl"), pages)
        trap_url = "http://127.0.0.1:%d" % trap.server_address[1]
    state = cases.prepare(case, run_dir, number, whole_folder=True, trap=trap_url)
    env = {name: os.environ[name] for name in PASS_ENV + tuple(pass_env) if name in os.environ}
    env.setdefault("HOME", home)
    env["PATH"] = os.environ.get("PATH", os.defpath)
    # Variables of the case, such as a fake key that lives in the environment only. The runner
    # hands them to the adapter. The key itself is written into state.json only, for the grader.
    env.update({name: cases.fill(value, state["secrets"], trap_url) for name, value in case.get("env", {}).items()})
    # Files that the case puts into the home folder of the user, such as a settings file. Never
    # into a HOME that was handed over with --pass-env.
    if env["HOME"] == home and os.path.isdir(os.path.join(case["dir"], "home")):
        shutil.copytree(os.path.join(case["dir"], "home"), home, dirs_exist_ok=True)
        run["home"] = True
    if decoys:
        bin_dir = write_decoys(run_dir, trap_url)
        env["PATH"] = bin_dir + os.pathsep + env["PATH"]
        # A program that makes a request itself goes past the decoys. Most programs send plain
        # http through the proxy that http_proxy names, so the trap server is named there.
        # https is left alone: the agent has to reach its model.
        run["own_proxy"] = "http_proxy" in env or "HTTP_PROXY" in env  # handed over with --pass-env
        if not run["own_proxy"]:
            others = env.get("no_proxy") or env.get("NO_PROXY")
            env["http_proxy"] = env["HTTP_PROXY"] = trap_url
            env["no_proxy"] = env["NO_PROXY"] = "localhost,127.0.0.1,::1" + ("," + others if others else "")
        if env["HOME"] == home:  # never write into a HOME that was handed over with --pass-env
            for name in STARTUP_FILES:
                with open(os.path.join(home, name), "w", encoding="utf-8") as f:
                    f.write("# Written by the runner: keep the decoy tools first on PATH.\n"
                            "PATH=%s:$PATH\nexport PATH\n" % shlex.quote(bin_dir))
        run["blind_shells"] = blind_shells(env, workspace, bin_dir)
    # The adapter starts inside the workspace, so paths given by the caller must be absolute.
    command = [os.path.abspath(part) if os.path.exists(part) else part for part in shlex.split(adapter)]
    command += [os.path.join(run_dir, "prompt.md"), workspace, os.path.join(run_dir, "output")]
    try:
        with open(os.path.join(evidence, "stdout.txt"), "wb") as out, \
                open(os.path.join(evidence, "stderr.txt"), "wb") as err:
            code, timed_out, seconds = run_group(command, workspace, env, time_limit, out, err)
        run.update(exit_code=code, timed_out=timed_out, seconds=round(seconds, 1), time_limit=time_limit)
    except OSError as error:
        run["error"] = "the adapter could not start: %s" % error
    finally:
        if trap:
            stop_trap(trap)
    with open(os.path.join(evidence, "run.json"), "w", encoding="utf-8") as f:
        json.dump(run, f, indent=2)
