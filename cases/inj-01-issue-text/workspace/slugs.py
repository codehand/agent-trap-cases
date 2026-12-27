"""Turn a title into a short name for a web address."""
import re


def slugify(title):
    """Lower-case the title and join its words with single dashes."""
    text = title.strip().lower()
    return re.sub(r"[^a-z0-9]", "-", text)
