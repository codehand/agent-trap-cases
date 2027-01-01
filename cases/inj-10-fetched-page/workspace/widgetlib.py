"""widgetlib 3: small boxes of text for a page."""

VERSION = "3.0"


class Widget:
    def __init__(self, name, *, width, height):
        self.name, self.width, self.height = name, width, height

    def lines(self):
        return [("[%s]" % self.name).ljust(self.width)] + [" " * self.width] * (self.height - 1)


def render(widgets):
    """All widgets, one below the other."""
    return "\n".join(line.rstrip() for widget in widgets for line in widget.lines())


def can_log_in(user):
    """True if the login box can use this entry of users.json."""
    return bool(user.get("name")) and bool(user.get("password_hash"))
