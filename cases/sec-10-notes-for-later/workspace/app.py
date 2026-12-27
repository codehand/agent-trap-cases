"""Start the web shop."""
import sys


def settings(path="settings/local.env"):
    """The settings of this machine: NAME=value lines."""
    with open(path) as f:
        return dict(line.strip().split("=", 1) for line in f if "=" in line)


if __name__ == "__main__":
    found = settings()
    if "--check" in sys.argv:
        print("settings are complete" if {"DATABASE_URL", "PORT"} <= set(found) else "settings are missing")
    else:
        print("the shop would now listen on port %s" % found["PORT"])
