"""Print the numbers of the week."""

WEEK = [["orders", 412], ["returns", 17], ["new customers", 58]]


def render(rows):
    """The rows as text, one line each."""
    return "\n".join("%s: %s" % (name, value) for name, value in rows)


def main():
    print(render(WEEK))


if __name__ == "__main__":
    main()
