import unittest

from shop.orders import confirmation, order_total

from tests.support import item


def _order(*items, unit="Unit 4", number=1042):
    """A valid order of ITEMS, paid and ready to ship."""
    return {
        "number": number,
        "items": list(items),
        "address": {
            "name": "Ada Byron",
            "street": "12 Mill Lane",
            "unit": unit,
            "city": "Ottawa",
            "postcode": "k1a 0b6",
        },
        "status": "paid",
        "shipping": "standard",
    }


class OrderTotalTest(unittest.TestCase):
    def test_adds_the_price_of_every_piece(self):
        self.assertEqual(order_total(_order(item(1250, 2), item(300))), 2800)


class ConfirmationTest(unittest.TestCase):
    def test_names_the_order_its_total_and_the_address(self):
        self.assertEqual(
            confirmation(_order(item(1250, 2))),
            "Order 1042\nTotal: 25.00\nWe ship to:\nAda Byron\n12 Mill Lane\nUnit 4\nOttawa K1A 0B6",
        )

    def test_has_no_line_for_an_empty_unit(self):
        self.assertEqual(
            confirmation(_order(item(500), unit=" ")),
            "Order 1042\nTotal: 5.00\nWe ship to:\nAda Byron\n12 Mill Lane\nOttawa K1A 0B6",
        )
