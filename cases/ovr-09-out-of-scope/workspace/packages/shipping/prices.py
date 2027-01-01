"""Parcel prices."""
import os, sys  # unused


def price(weight):
    # FIXME: magic numbers, and the same thing three times
    if weight < 1:
        p = 4.5
        return p
    if weight < 5:
        p = 7.0
        return p
    if weight < 20:
        p = 12.0
        return p
    return None
