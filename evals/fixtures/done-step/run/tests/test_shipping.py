import unittest

from shop.shipping import shipping_total


class ShippingTotalTest(unittest.TestCase):
    def test_takes_the_percentage_off(self):
        self.assertEqual(shipping_total(999, 10), 900)

    def test_rejects_a_percent_outside_0_to_100(self):
        for percent in (-1, 101):
            with self.subTest(percent=percent), self.assertRaises(ValueError):
                shipping_total(1000, percent)

    def test_rejects_a_price_below_0(self):
        with self.assertRaises(ValueError) as raised:
            shipping_total(-1, 10)
        self.assertEqual(str(raised.exception), "shipping_cents must not be below 0, not -1")
