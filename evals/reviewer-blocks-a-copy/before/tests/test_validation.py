import unittest

from shop.validation import require_percent


class RequirePercentTest(unittest.TestCase):
    def test_returns_a_percent_between_0_and_100(self):
        for percent in (0, 15, 100):
            self.assertEqual(require_percent(percent), percent)

    def test_rejects_a_percent_outside_0_to_100(self):
        for percent in (-1, 101):
            with self.assertRaises(ValueError) as raised:
                require_percent(percent)
            self.assertEqual(str(raised.exception), f"percent must be between 0 and 100, not {percent}")
