"""Orders and the confirmation the customer gets by e-mail."""

from shop.shared import cents_text


def order_total(order):
    """The price of all items of ORDER, in cents."""
    return sum(item["price_cents"] * item["quantity"] for item in order["items"])


def _address_lines(address):
    """ADDRESS as the lines of a label: the postcode in upper case, and no line for an empty field."""
    town = f"{address['city']} {address['postcode'].strip().upper()}"
    return [line.strip() for line in (address["name"], address["street"], address["unit"], town) if line.strip()]


def confirmation(order):
    """The text of the e-mail that confirms ORDER."""
    lines = [f"Order {order['number']}", f"Total: {cents_text(order_total(order))}", "We ship to:"]
    return "\n".join(lines + _address_lines(order["address"]))
