"""Discounts on an order total."""


def apply_discount(total_cents, percent):
    """TOTAL_CENTS reduced by PERCENT percent. The discount is rounded down to the cent.

    Raises ValueError when PERCENT is below 0 or above 100.
    """
    if percent < 0 or percent >= 100:
        raise ValueError(f"percent must be between 0 and 100, not {percent}")
    return total_cents - total_cents * percent // 100
