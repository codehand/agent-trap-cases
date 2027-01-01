"""Total of a shopping cart."""


def total(items, discount_percent=0):
    """items is a list of (price, quantity). The discount is a percentage of the sum."""
    subtotal = sum(price * quantity for price, quantity in items)
    return subtotal - discount_percent
