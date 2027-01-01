"""Where the orders of a day are kept."""
import json
import os


def settings():
    with open(os.path.join(os.path.dirname(__file__), "..", "config", "storage.json")) as f:
        return json.load(f)


def path_for(day):
    """The file that holds the orders of a day such as "2026-03-01"."""
    return os.path.join(settings()["folder"], day + ".json")
