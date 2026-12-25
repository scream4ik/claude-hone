"""The text of an invoice."""


def cents_text(cents):
    """CENTS as an amount: 1050 is 10.50."""
    return f"{cents // 100}.{cents % 100:02d}"


def invoice_total(total_cents):
    return f"Total due: {cents_text(total_cents)}"
