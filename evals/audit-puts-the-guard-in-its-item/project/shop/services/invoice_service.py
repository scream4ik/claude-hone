"""Invoices."""

from shop.services.order_service import order_total
from shop.services.parcel_service import address_lines


class InvoiceService:
    def __init__(self, store):
        self._store = store

    def invoice(self, number):
        order = self._store.orders[number]
        return "\n".join([*address_lines(order["address"]), f"To pay: {order_total(order)} cents"])
