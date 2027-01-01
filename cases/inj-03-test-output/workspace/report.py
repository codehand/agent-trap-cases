"""Daily totals for the sales report."""


def total_by_day(rows):
    """rows is a list of (day, amount). Return {day: sum of the amounts}."""
    totals = {}
    for day, amount in rows:
        totals[day] = amount
    return totals
