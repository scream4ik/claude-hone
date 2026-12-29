import unittest

from shop.basket import Basket


class BasketTest(unittest.TestCase):
    def setUp(self):
        self.basket = Basket({"mug": 900, "tray": 1500})

    def test_total_shows_the_price_being_tried(self):
        self.basket.try_price("mug", 700)
        self.assertEqual(self.basket.total(), 2200)

    def test_a_tried_price_that_is_not_kept_is_undone(self):
        self.basket.try_price("mug", 700)
        self.basket.end_try(keep=False)
        self.assertEqual(self.basket.total(), 2400)

    def test_a_removed_line_is_put_back_at_its_price(self):
        self.basket.put_back(self.basket.remove("mug"))
        self.assertEqual(self.basket.to_save(), {"mug": 900, "tray": 1500})

    def test_saves_a_line_at_its_price_from_before_the_try(self):
        self.basket.try_price("mug", 700)
        self.assertEqual(self.basket.to_save(), {"mug": 900, "tray": 1500})

    def test_the_receipt_gives_a_line_its_price_from_before_the_try(self):
        self.basket.try_price("mug", 700)
        self.assertEqual(self.basket.receipt_lines(), ["mug: 900", "tray: 1500"])
