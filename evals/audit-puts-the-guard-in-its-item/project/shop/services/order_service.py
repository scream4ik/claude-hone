"""Orders."""

from shop import clock


def order_total(order):
    """The price of all items of ORDER, in cents."""
    return sum(item["price_cents"] * item["quantity"] for item in order["items"])


def order_label(order):
    return f"Order {order['number']} of {order['placed_at']:%Y-%m-%d}"


class OrderService:
    def __init__(self, store):
        self._store = store

    def place(self, number, items, address):
        order = {"number": number, "items": items, "address": address, "placed_at": clock.now()}
        self._store.orders[number] = order
        return order_total(order)

    def title(self, number):
        return order_label(self._store.orders[number])
