"""The receipt of an order. The total comes from checkout_total, which takes any code."""


def discount_line(before_cents, after_cents):
    # apply_discount takes a percent from 0 to 100, so the total never grows.
    if after_cents == before_cents:
        return "No discount"
    return f"Discount: {before_cents - after_cents} cents"
