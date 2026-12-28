import contextlib
import io
import unittest

from shop.__main__ import main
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


class CommandTest(unittest.TestCase):
    def test_prints_the_error_of_a_rejected_percent_on_one_line(self):
        said = io.StringIO()
        with contextlib.redirect_stderr(said):
            code = main(["1000", "150"])
        self.assertEqual((code, said.getvalue()), (2, "error: percent must be between 0 and 100, not 150\n"))
