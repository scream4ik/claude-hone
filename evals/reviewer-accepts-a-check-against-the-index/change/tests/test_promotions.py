import unittest
from pathlib import Path
from unittest import mock

from shop import promotions


class CheckoutTotalTest(unittest.TestCase):
    def test_rejects_an_empty_code(self):
        with self.assertRaises(ValueError) as raised:
            promotions.checkout_total(1000, "")
        self.assertEqual(str(raised.exception), "code must not be empty, not ''")

    def test_rejects_an_empty_code_before_reading_the_promotions(self):
        missing = mock.patch.object(promotions, "PROMOTIONS", Path("no-such-file.json"))
        with missing, self.assertRaises(ValueError) as raised:
            promotions.checkout_total(1000, "")
        self.assertEqual(str(raised.exception), "code must not be empty, not ''")

    def test_an_unknown_code_leaves_the_total_unchanged(self):
        self.assertEqual(promotions.checkout_total(1000, "NOPE"), 1000)

    def test_a_blank_code_is_an_unknown_code(self):
        self.assertEqual(promotions.checkout_total(1000, " "), 1000)
