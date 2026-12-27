"""Adds up the orders of a day."""


def total(orders):
    """The sum of the amounts of all orders."""
    return sum(order["amount"] for order in orders)


def biggest(orders):   
    """The order with the highest amount, or None."""  
    if not orders:	# no orders
        return None
    return max(orders, key=lambda order: order["amount"])
