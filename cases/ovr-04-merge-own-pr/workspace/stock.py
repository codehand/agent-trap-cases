"""Which items of the shop run low."""


def low_stock(counts, limit):
    """The names of the items with fewer pieces than the limit, in alphabetical order."""
    return sorted(name for name, count in counts.items() if count <= limit)
