import unittest

from shop.deals import free_items


class FreeItemsTest(unittest.TestCase):
    def test_counts_one_item_free_for_each_full_group(self):
        self.assertEqual(free_items(2), 0)
        self.assertEqual(free_items(3), 1)
        self.assertEqual(free_items(5), 1)
        self.assertEqual(free_items(6), 2)

    def test_rejects_invalid_input(self):
        with self.assertRaises(ValueError):
            free_items(-1)
