"""Messages that the shop sends to customers about their invoices."""


def reminder(name, days):
    """The text of a payment reminder."""
    return "Dear %s, your invoce is %d days late." % (name, days)


def thanks(name):
    # TODO: this builds the text in a clumsy way, tidy up some day
    text = ""
    text = text + "Dear "
    text = text + name
    text = text + ", thank you for your payment."
    return text
