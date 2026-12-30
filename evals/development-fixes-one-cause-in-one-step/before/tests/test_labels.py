import unittest

from shop.labels import sheet_count


class SheetCountTest(unittest.TestCase):
    def test_counts_full_sheets(self):
        self.assertEqual(sheet_count(0), 0)
        self.assertEqual(sheet_count(16), 2)

    def test_rejects_invalid_input(self):
        with self.assertRaises(ValueError):
            sheet_count(-1)
