import tempfile
import unittest
from pathlib import Path
from unittest import mock

from shop import receipts


class ReceiptsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        patched = mock.patch.object(receipts, "RECEIPTS", Path(folder.name) / "receipts")
        patched.start()
        self.addCleanup(patched.stop)

    def test_a_saved_receipt_reads_back(self):
        receipts.save_receipt("1001", "Mug 1200\n")
        self.assertEqual(receipts.read_receipt("1001"), "Mug 1200\n")

    def test_an_order_without_a_receipt_gives_none(self):
        receipts.save_receipt("1001", "Mug 1200\n")
        self.assertIsNone(receipts.read_receipt("1002"))

    def test_a_note_is_the_last_line_of_the_receipt(self):
        receipts.save_receipt("1001", "Mug 1200\n")
        receipts.add_note("1001", "gift wrapped")
        receipts.add_note("1001", "sent on Monday")
        self.assertEqual(receipts.read_receipt("1001"), "Mug 1200\ngift wrapped\nsent on Monday\n")
