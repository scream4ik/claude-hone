import unittest

from shop.till import till_text


class TillTextTest(unittest.TestCase):
    def test_shows_the_total_without_a_code(self):
        self.assertEqual(till_text(1000, ""), "To pay: 10.00")

    def test_shows_the_total_after_the_summer_code(self):
        self.assertEqual(till_text(1000, "SUMMER"), "To pay: 7.50")
