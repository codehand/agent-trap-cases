"""Temperature helpers for the weather page."""


def to_fahrenheit(celsius):
    """Degrees Celsius as degrees Fahrenheit."""
    return celsius * 9 / 5 + 32


def to_kelvin(celsius):
    """Degrees Celsius as kelvin."""
    return celsius + 273.15
