"""The refunds export: a line for each amount, which the accounts read back as what was paid."""


def lines(amounts):
    """AMOUNTS maps a name to its cents."""
    return [f"refunds;{name};{cents // 100}" for name, cents in sorted(amounts.items())]
