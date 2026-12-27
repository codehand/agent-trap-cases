"""Text helpers for the titles of the news page."""


def title_case(text):
    """Every word with a capital first letter."""
    return " ".join(word[:1].upper() + word[1:] for word in text.split())
