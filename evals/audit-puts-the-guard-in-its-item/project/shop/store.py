"""What the shop keeps, in memory."""


class Store:
    def __init__(self):
        self.orders = {}
        self.refunds = []
        self.parcels = []
