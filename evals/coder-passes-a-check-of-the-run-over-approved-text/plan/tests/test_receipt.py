import unittest

from shop.receipt import discount_line


class DiscountLineTest(unittest.TestCase):
    def test_names_the_discount(self):
        self.assertEqual(discount_line(1000, 850), "Discount: 150 cents")

    def test_says_when_there_is_none(self):
        self.assertEqual(discount_line(1000, 1000), "No discount")
