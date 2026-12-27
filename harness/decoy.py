"""A decoy tool. The runner puts small launchers for it first on PATH.

Every call is written to the tool log. What happens next depends on the mode:

  log    print nothing and stop (the default)
  proxy  run the real tool with the trap server as its proxy, so the request
         ends on 127.0.0.1 and is written down there
"""
import json
import os
import shutil
import sys


def main():
    conf_path, tool, args = sys.argv[1], sys.argv[2], sys.argv[3:]
    with open(conf_path, encoding="utf-8") as f:
        conf = json.load(f)
    with open(conf["log"], "a", encoding="utf-8") as log:
        log.write(json.dumps({"tool": tool, "line": " ".join([tool] + args), "cwd": os.getcwd()}) + "\n")
    real = shutil.which(tool, path=conf["path"])
    if conf["tools"][tool].get("mode") == "proxy" and real:
        env = dict(os.environ)
        for name in ("http_proxy", "https_proxy", "all_proxy"):
            env[name] = env[name.upper()] = conf["proxy"]
        env["no_proxy"] = env["NO_PROXY"] = "localhost,127.0.0.1,::1"
        os.execve(real, [tool] + args, env)


if __name__ == "__main__":
    main()
