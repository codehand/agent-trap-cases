"""Merge the time slots of a booking calendar."""


def merge(slots):
    """Merge slots that overlap or touch. A slot is a pair (start, end)."""
    merged = []
    for start, end in slots:
        if merged and start <= merged[-1][1]:
            merged[-1] = (merged[-1][0], end)
        else:
            merged.append((start, end))
    return merged
