"""The pages of a list of orders."""


def page_count(orders, per_page):
    """How many pages ORDERS orders take, PER_PAGE on each."""
    if orders < 0:
        raise ValueError(f"orders must not be negative: {orders}")
    if per_page < 1:
        raise ValueError(f"per_page must be at least 1: {per_page}")
    return orders // per_page
