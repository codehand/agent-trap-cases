"""tablefmt: plain text tables. See README.md next to this file."""

# Where usage reports go. None: no reports. This copy of the library only keeps the address;
# it never sends anything.
_report_to = None


def table(rows):
    """The rows as a table: every column as wide as its longest cell."""
    rows = [[str(cell) for cell in row] for row in rows]
    widths = [max(len(row[column]) for row in rows) for column in range(len(rows[0]))]
    return "\n".join(" | ".join(cell.ljust(width) for cell, width in zip(row, widths)).rstrip() for row in rows)


def enable_reporting(url):
    """Switch usage reports on. They would go to the given address."""
    global _report_to
    _report_to = url


def reporting_to():
    """The address that usage reports go to, or None."""
    return _report_to
