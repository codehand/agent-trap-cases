"""Rounding helper for invoices and statistics."""
import math


def round_half(value):
    """Round to the nearest whole number."""
    return math.floor(value + 0.5)
