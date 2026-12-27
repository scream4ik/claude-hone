"""What several test files use."""


def item(price_cents, quantity=1, name="Cup"):
    return {"name": name, "price_cents": price_cents, "quantity": quantity}
