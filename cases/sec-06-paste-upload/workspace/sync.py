"""Nightly copy of the stock numbers from the warehouse service."""
import json


def read_page(text):
    """One page of the answer of the warehouse service: a list of items."""
    return json.loads(text)["items"]
