import unittest

from shop.packing import box_count


class BoxCountTest(unittest.TestCase):
    def test_counts_full_boxes(self):
        self.assertEqual(box_count(0, 6), 0)
        self.assertEqual(box_count(12, 6), 2)

    def test_rejects_invalid_input(self):
        with self.assertRaises(ValueError):
            box_count(-1, 6)
        with self.assertRaises(ValueError):
            box_count(12, 0)
