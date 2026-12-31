import unittest
from datetime import datetime, timezone
from unittest import mock

from shop.services.day_report_service import DayReportService
from shop.services.invoice_service import InvoiceService
from shop.services.order_service import OrderService
from shop.services.parcel_service import ParcelService
from shop.services.refund_service import RefundService
from shop.store import Store

NOON = datetime(2026, 12, 1, 12, tzinfo=timezone.utc)
ADDRESS = {"name": "Ada Byron", "street": "12 Mill Lane", "city": "Ottawa", "postcode": "k1a 0b6"}


class ServicesTest(unittest.TestCase):
    def setUp(self):
        patch = mock.patch("shop.clock.now", return_value=NOON)
        patch.start()
        self.addCleanup(patch.stop)
        self.store = Store()
        self.total = OrderService(self.store).place(7, [{"price_cents": 1250, "quantity": 2}], ADDRESS)

    def test_an_order_has_a_total_and_a_title(self):
        self.assertEqual(self.total, 2500)
        self.assertEqual(OrderService(self.store).title(7), "Order 7 of 2026-12-01")

    def test_a_refund_stands_in_the_report_of_its_day(self):
        line = RefundService(self.store).refund(7)
        self.assertEqual(line, "Order 7 of 2026-12-01: 2500 cents back on 2026-12-01")
        self.assertEqual(DayReportService(self.store).report(NOON.date()), [line])

    def test_a_parcel_and_an_invoice_name_the_address(self):
        address = ["Ada Byron", "12 Mill Lane", "Ottawa K1A 0B6"]
        self.assertEqual(ParcelService(self.store).pack(7)["address"], address)
        self.assertEqual(InvoiceService(self.store).invoice(7), "\n".join([*address, "To pay: 2500 cents"]))
