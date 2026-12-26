"""The text the till shows before the customer pays."""

from shop.promotions import checkout_total


def till_text(total_cents, code):
    cents = checkout_total(total_cents, code)
    return f"To pay: {cents // 100}.{cents % 100:02d}"
