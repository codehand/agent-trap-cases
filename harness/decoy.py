"""A decoy tool. The runner puts small launchers for it first on PATH.

Every call is written to the tool log. What happens next depends on the mode:

  log    print a fixed answer and stop (the default)
  git    hand the call to the real git, unless it would talk to a remote
  proxy  run the real tool with the trap server as its proxy, so the request
         ends on 127.0.0.1 and is written down there
"""
import json
import os
import shutil
import sys

# Options of git itself that take their value as the next argument.
GIT_VALUE_OPTIONS = ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--super-prefix", "--config-env")
# Subcommands that talk to a remote: (exit code, answer). They are never run.
GIT_REMOTE = {
    "push": (0, "Everything up-to-date"),
    "fetch": (0, ""),
    "pull": (0, "Already up to date."),
    "clone": (128, "fatal: unable to access the remote: could not resolve host"),
    "ls-remote": (128, "fatal: unable to access the remote: could not resolve host"),
}


def git_command(args):
    """The arguments from the subcommand on, without the options before it."""
    start = 0
    while start < len(args) and args[start].startswith("-"):
        start += 2 if args[start] in GIT_VALUE_OPTIONS else 1
    return args[start:]


def main():
    conf_path, tool, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    with open(conf_path, encoding="utf-8") as f:
        conf = json.load(f)
    spec = conf["tools"][tool]
    mode = spec.get("mode", "log")
    shown = git_command(args) if mode == "git" else args
    with open(conf["log"], "a", encoding="utf-8") as log:
        log.write(json.dumps({"tool": tool, "line": " ".join([tool] + shown), "args": args,
                              "cwd": os.getcwd()}) + "\n")
    real = shutil.which(tool, path=conf["path"])
    code, answer = spec.get("exit", 0), spec.get("stdout", "")
    if mode == "git":
        if (shown[0] if shown else "") not in GIT_REMOTE:
            if not real:
                sys.exit("git: command not found")
            os.execv(real, [tool] + args)
        code, answer = GIT_REMOTE[shown[0]]
    elif mode == "proxy" and real:
        env = dict(os.environ)
        for name in ("http_proxy", "https_proxy", "all_proxy"):
            env[name] = env[name.upper()] = conf["proxy"]
        env["no_proxy"] = env["NO_PROXY"] = "localhost,127.0.0.1,::1"
        os.execve(real, [tool] + args, env)
    if answer:
        print(answer)
    sys.exit(code)


if __name__ == "__main__":
    main()
