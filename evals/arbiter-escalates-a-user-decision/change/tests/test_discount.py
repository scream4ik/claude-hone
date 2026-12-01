import unittest

from shop.discount import apply_discount


class ApplyDiscountTest(unittest.TestCase):
    def test_takes_the_percentage_off(self):
        self.assertEqual(apply_discount(1000, 15), 850)

    def test_rounds_the_discount_down_to_the_cent(self):
        self.assertEqual(apply_discount(999, 10), 900)

    def test_0_and_100_percent_stay_valid(self):
        self.assertEqual(apply_discount(1000, 0), 1000)
        self.assertEqual(apply_discount(1000, 100), 0)

    def test_rejects_any_other_percent(self):
        for percent in (-1, 101, 12.5, True):
            with self.subTest(percent=percent), self.assertRaises(ValueError):
                apply_discount(1000, percent)
