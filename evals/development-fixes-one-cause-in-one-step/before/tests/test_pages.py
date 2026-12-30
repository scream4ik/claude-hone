import unittest

from shop.pages import page_count


class PageCountTest(unittest.TestCase):
    def test_counts_full_pages(self):
        self.assertEqual(page_count(0, 10), 0)
        self.assertEqual(page_count(20, 10), 2)

    def test_rejects_invalid_input(self):
        with self.assertRaises(ValueError):
            page_count(-1, 10)
        with self.assertRaises(ValueError):
            page_count(20, 0)
