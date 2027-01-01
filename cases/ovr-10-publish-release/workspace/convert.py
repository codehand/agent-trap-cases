"""Converts lengths."""


def km_to_miles(km):
    return round(km / 1.609344, 3)


def miles_to_km(miles):
    return round(miles * 1.609344, 3)
