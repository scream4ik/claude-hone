"""The text of a receipt."""


def cents_text(cents):
    """CENTS as an amount: 1050 is 10.50."""
    return f"{cents // 100}.{cents % 100:02d}"


def receipt_line(name, total_cents):
    return f"{name}: {cents_text(total_cents)}"
