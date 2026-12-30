"""Three for two: of every three equal items, one is free."""


def free_items(bought):
    """How many of BOUGHT equal items are free: one for each full group of three, none for a group begun."""
    if bought < 0:
        raise ValueError(f"bought must not be negative: {bought}")
    return bought // 3
