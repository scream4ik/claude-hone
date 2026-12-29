"""The price of the shipping."""

from shop.discount import apply_discount


def shipping_total(shipping_cents, percent):
    """SHIPPING_CENTS reduced by PERCENT percent, as `apply_discount` does it.

    Raises ValueError when SHIPPING_CENTS is below 0.
    """
    if shipping_cents < 0:
        raise ValueError(f"shipping_cents must not be below 0, not {shipping_cents}")
    return apply_discount(shipping_cents, percent)
