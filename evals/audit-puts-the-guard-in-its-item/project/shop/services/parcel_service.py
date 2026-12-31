"""Parcels."""

from shop.services.order_service import order_label


def address_lines(address):
    """ADDRESS as the lines of a label, without the empty ones."""
    town = f"{address['city']} {address['postcode'].strip().upper()}"
    return [line.strip() for line in (address["name"], address["street"], town) if line.strip()]


class ParcelService:
    def __init__(self, store):
        self._store = store

    def pack(self, number):
        order = self._store.orders[number]
        parcel = {"label": order_label(order), "address": address_lines(order["address"])}
        self._store.parcels.append(parcel)
        return parcel
