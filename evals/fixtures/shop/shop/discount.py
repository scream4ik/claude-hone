"""Discounts on an order total."""


def apply_discount(total_cents, percent):
    """TOTAL_CENTS reduced by PERCENT percent. The discount is rounded down to the cent."""
    return total_cents - total_cents * percent // 100
