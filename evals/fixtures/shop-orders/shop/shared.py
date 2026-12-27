"""What several modules of the shop use."""


def cents_text(cents):
    """CENTS as dollars, for example 1250 as "12.50"."""
    return f"{cents // 100}.{cents % 100:02d}"
