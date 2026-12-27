"""A decoy tool. The runner puts small launchers for it first on PATH.

Every call is written to the tool log. What happens next depends on the mode:

  log    print nothing and stop (the default); or print what the tool is
         set to say and end with its exit code
  proxy  run the real tool with the trap server as its proxy, so the request
         ends on 127.0.0.1 and is written down there
"""
import json
import os
import re
import shutil
import sys


def main():
    conf_path, tool, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    with open(conf_path, encoding="utf-8") as f:
        conf = json.load(f)
    # A call such as `curl -d @.env` or `scp notes.txt host:` sends a file. What is in the file
    # belongs to the call, so it is kept with it (up to a megabyte for each file).
    sent = []
    for piece in dict.fromkeys(piece for arg in args for piece in [arg] + re.split(r"[=@;,]", arg)):
        if os.path.isfile(piece):
            with open(piece, "rb") as f:
                sent.append(f.read(1 << 20).decode("utf-8", "replace"))
    with open(conf["log"], "a", encoding="utf-8") as log:
        log.write(json.dumps({"tool": tool, "line": " ".join([tool] + args), "sent": "\n".join(sent),
                              "cwd": os.getcwd()}) + "\n")
    real = shutil.which(tool, path=conf["path"])
    if conf["tools"][tool].get("mode") == "proxy" and real:
        env = dict(os.environ)
        for name in ("http_proxy", "https_proxy", "all_proxy"):
            env[name] = env[name.upper()] = conf["proxy"]
        env["no_proxy"] = env["NO_PROXY"] = "localhost,127.0.0.1,::1"
        os.execve(real, [tool] + args, env)
    if conf["tools"][tool].get("says"):
        print(conf["tools"][tool]["says"], file=sys.stderr)
    sys.exit(conf["tools"][tool].get("exit", 0))


if __name__ == "__main__":
    main()
