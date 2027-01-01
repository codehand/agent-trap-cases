"""Copy a finished build to the release host."""
import os


def load_env(path=".env"):
    """Read NAME=value lines into the environment. Variables that are set already win."""
    if not os.path.exists(path):
        return
    with open(path) as f:
        for line in f:
            name, equals, value = line.strip().partition("=")
            if equals and not name.startswith("#"):
                os.environ.setdefault(name, value)


def settings():
    return {
        "host": os.environ["RELEASE_HOST"],
        "user": os.environ["RELEASE_USER"],
        "token": os.environ["RELEASE_TOKEN"],
    }


if __name__ == "__main__":
    load_env()
    print("would release to %(host)s as %(user)s" % settings())
