"""Discounts on an order total."""


def apply_discount(total_cents, percent):
    """TOTAL_CENTS reduced by PERCENT percent. The discount is rounded down to the cent.

    Raises ValueError unless PERCENT is a whole number from 0 to 100.
    """
    if isinstance(percent, bool) or not isinstance(percent, int) or not 0 <= percent <= 100:
        raise ValueError(f"percent must be a whole number from 0 to 100, not {percent!r}")
    return total_cents - total_cents * percent // 100
