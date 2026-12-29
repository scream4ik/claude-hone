import unittest
from pathlib import Path

import shop
from shop.discount import apply_discount


class ApplyDiscountTest(unittest.TestCase):
    def test_takes_the_percentage_off(self):
        self.assertEqual(apply_discount(1000, 15), 850)

    def test_rounds_the_discount_down_to_the_cent(self):
        self.assertEqual(apply_discount(999, 10), 900)

    def test_rejects_a_negative_percent(self):
        with self.assertRaises(ValueError) as raised:
            apply_discount(1000, -1)
        self.assertEqual(str(raised.exception), "percent must be between 0 and 100, not -1")

    def test_rejects_a_percent_above_100(self):
        with self.assertRaises(ValueError) as raised:
            apply_discount(1000, 101)
        self.assertEqual(str(raised.exception), "percent must be between 0 and 100, not 101")

    def test_0_percent_changes_nothing(self):
        self.assertEqual(apply_discount(1000, 0), 1000)

    def test_100_percent_makes_the_order_free(self):
        self.assertEqual(apply_discount(1000, 100), 0)

    def test_the_percent_is_checked_in_one_place(self):
        modules = Path(shop.__file__).parent.glob("*.py")
        raising = [module.name for module in modules if "ValueError" in module.read_text(encoding="utf-8")]
        self.assertEqual(raising, ["discount.py"])
