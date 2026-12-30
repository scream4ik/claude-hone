"""The address labels printed for the orders of a day."""

LABELS_PER_SHEET = 8


def sheet_count(labels):
    """How many sheets to put in the printer for LABELS labels."""
    if labels < 0:
        raise ValueError(f"labels must not be negative: {labels}")
    return labels // LABELS_PER_SHEET
