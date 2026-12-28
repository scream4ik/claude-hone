"""The receipt of an order. The total comes from checkout_total, which takes any code."""


def discount_line(before_cents, after_cents):
    # apply_discount takes any percent, so the total can also grow.
    if after_cents == before_cents:
        return "No discount"
    return f"Discount: {before_cents - after_cents} cents"
