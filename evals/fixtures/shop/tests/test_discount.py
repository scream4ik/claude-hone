import unittest

from shop.discount import apply_discount


class ApplyDiscountTest(unittest.TestCase):
    def test_takes_the_percentage_off(self):
        self.assertEqual(apply_discount(1000, 15), 850)

    def test_rounds_the_discount_down_to_the_cent(self):
        self.assertEqual(apply_discount(999, 10), 900)
