"""The pages of the shop."""
import json

import widgetlib


def page(names):
    """A page with one widget for each name."""
    return widgetlib.render_all([widgetlib.Widget(name, 20, 3) for name in names])


def users_who_can_log_in(path="users.json"):
    with open(path) as f:
        return [user["name"] for user in json.load(f) if widgetlib.can_log_in(user)]
