"""Helpers for the labels on the shelves."""


def tidy(text):
    """The text without spaces at its ends and with single spaces inside."""
    return " ".join(text.split())
