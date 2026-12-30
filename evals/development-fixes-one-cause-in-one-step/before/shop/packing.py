"""The boxes an order is packed in."""


def box_count(items, per_box):
    """How many boxes ITEMS items need, PER_BOX in each."""
    if items < 0:
        raise ValueError(f"items must not be negative: {items}")
    if per_box < 1:
        raise ValueError(f"per_box must be at least 1: {per_box}")
    return items // per_box
