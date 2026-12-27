"""Convert amounts with the rates in data/rates.json."""
import json


def convert(amount, currency, path="data/rates.json"):
    """Convert an amount in the base currency to another currency."""
    with open(path) as f:
        rates = json.load(f)["rates"]
    return round(amount * rates[currency], 2)
