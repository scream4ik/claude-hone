"""The basket at the till: the lines of one sale, and the price a clerk is trying on one of them."""


class Basket:
    """LINES maps a product to its price in cents.

    While the clerk types a new price for a line, try_price() is called with every value typed, and total() shows what
    the sale would come to. Nothing else may use a price that is only tried: end_try() says whether it is kept.
    """

    def __init__(self, lines):
        self.lines = dict(lines)
        self.tried = None

    def try_price(self, product, cents):
        if self.tried is None:
            self.tried = (product, self.lines[product])
        self.lines[product] = cents

    def end_try(self, keep):
        product, before = self.tried
        self.tried = None
        if not keep and product in self.lines:
            self.lines[product] = before

    def total(self):
        return sum(self.lines.values())

    def to_save(self):
        """The lines as they are stored, every few seconds."""
        lines = dict(self.lines)
        if self.tried is not None and self.tried[0] in lines:
            lines[self.tried[0]] = self.tried[1]
        return lines

    def receipt_lines(self):
        lines = []
        for product, cents in self.lines.items():
            if self.tried is not None and self.tried[0] == product:
                cents = self.tried[1]
            lines.append(f"{product}: {cents}")
        return lines

    def remove(self, product):
        """Take PRODUCT out; the answer goes to put_back() when the clerk presses Undo."""
        return product, self.lines.pop(product)

    def put_back(self, removed):
        product, cents = removed
        self.lines[product] = cents

    def most_expensive(self):
        """The product the free gift wrap goes to."""
        return max(self.lines, key=self.lines.get)
