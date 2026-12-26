import unittest

from shop.promotions import checkout_total


class CheckoutTotalTest(unittest.TestCase):
    def test_an_active_code_discounts_the_total(self):
        self.assertEqual(checkout_total(1000, "WELCOME"), 900)
