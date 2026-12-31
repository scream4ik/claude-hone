"""Refunds."""

from shop import clock
from shop.services.order_service import order_label, order_total


def refund_line(refund):
    return f"{refund['label']}: {refund['cents']} cents back on {refund['made_at']:%Y-%m-%d}"


class RefundService:
    def __init__(self, store):
        self._store = store

    def refund(self, number):
        order = self._store.orders[number]
        refund = {"label": order_label(order), "cents": order_total(order), "made_at": clock.now()}
        self._store.refunds.append(refund)
        return refund_line(refund)
